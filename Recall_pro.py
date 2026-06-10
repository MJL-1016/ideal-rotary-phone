import streamlit as st
import json
import uuid
import pandas as pd
import random
import re
import os
from datetime import date, timedelta
from typing import List, Dict

# ---------- 强制页面配置 ----------
st.set_page_config(page_title="Recall Pro - 智能记忆系统", page_icon="🧠", layout="wide")

# ---------- 多用户隔离：从URL参数获取用户标识 ----------
query_params = st.query_params
user_id = query_params.get("user", ["default"])[0]
# 清洗用户名，只允许字母数字下划线，避免文件系统问题
user_id = re.sub(r'[^a-zA-Z0-9_]', '_', user_id)
if not user_id:
    user_id = "default"

# 根据用户ID生成独立的数据文件
DATA_FILE = f"cards_{user_id}.json"
TODAY = date.today()

# ---------- 初始化主题等session状态 ----------
if "theme" not in st.session_state:
    st.session_state.theme = "light"
if "filter_tag" not in st.session_state:
    st.session_state.filter_tag = "全部"
if "search_keyword" not in st.session_state:
    st.session_state.search_keyword = ""

# ---------- 完整动态主题 CSS（覆盖所有可见元素）----------
def apply_theme():
    if st.session_state.theme == "dark":
        bg_app = "#0e1117"
        bg_sidebar = "#1e1e2a"
        bg_main = "rgba(30,30,40,0.9)"
        text_color = "#f0f0f0"
        border_color = "#444"
        input_bg = "#2a2a35"
        button_bg = "#3a3a4a"
        button_hover = "#4a4a5a"
        metric_bg = "rgba(50,50,65,0.6)"
    else:
        bg_app = "#f5f7fa"
        bg_sidebar = "#e9edf2"
        bg_main = "rgba(255,255,255,0.85)"
        text_color = "#1e1e2f"
        border_color = "#ddd"
        input_bg = "#ffffff"
        button_bg = "#ffffff"
        button_hover = "#f0f0f0"
        metric_bg = "rgba(0,0,0,0.05)"

    st.markdown(f"""
    <style>
        .stApp {{
            background: {bg_app};
        }}
        section[data-testid="stSidebar"] {{
            background: {bg_sidebar};
        }}
        .main .block-container {{
            max-width: 1000px;
            margin: 0 auto;
            background: {bg_main};
            backdrop-filter: blur(10px);
            border-radius: 56px;
            padding: 2rem;
            box-shadow: 0 25px 45px -12px rgba(0,0,0,0.2);
            margin-top: 1rem;
            margin-bottom: 1rem;
            border: 1px solid {border_color};
        }}
        html, body, .stMarkdown, p, h1, h2, h3, h4, label, .stTextInput label, .stSelectbox label, .stRadio label, .stCheckbox label {{
            color: {text_color} !important;
        }}
        .review-card {{
            background: {bg_main};
            border-radius: 28px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 8px 20px rgba(0,0,0,0.08);
            transition: all 0.3s cubic-bezier(0.2, 0, 0, 1);
            border: 1px solid {border_color};
        }}
        .review-card:hover {{
            transform: translateY(-6px);
            box-shadow: 0 20px 30px -12px rgba(0,0,0,0.15);
            background: {'rgba(45,45,55,0.95)' if st.session_state.theme == 'dark' else 'rgba(255,255,255,0.95)'};
        }}
        .stButton > button {{
            border-radius: 100px !important;
            padding: 0.4rem 1.2rem !important;
            font-weight: 500 !important;
            transition: all 0.2s ease !important;
            background-color: {button_bg} !important;
            color: {text_color} !important;
            border: 1px solid {border_color} !important;
        }}
        .stButton > button:hover {{
            transform: translateY(-2px);
            background-color: {button_hover} !important;
            border-color: {border_color} !important;
        }}
        .stTextInput input, .stTextArea textarea, .stSelectbox select {{
            background-color: {input_bg} !important;
            color: {text_color} !important;
            border-radius: 20px !important;
            border: 1px solid {border_color} !important;
        }}
        div[data-testid="stMetric"] {{
            background: {metric_bg};
            border-radius: 20px;
            padding: 0.8rem;
            border: 1px solid {border_color};
        }}
        .stAlert {{
            background-color: {'rgba(0,0,0,0.3)' if st.session_state.theme == 'dark' else 'rgba(255,255,255,0.8)'} !important;
            color: {text_color} !important;
        }}
        hr {{
            border-color: {border_color};
        }}
        .stSlider div {{
            color: {text_color} !important;
        }}
        ul[data-baseweb="menu"] {{
            background-color: {input_bg} !important;
        }}
        li[role="option"] {{
            color: {text_color} !important;
        }}
    </style>
    """, unsafe_allow_html=True)

# ---------- 数据读写（基于用户隔离的DATA_FILE）----------
def load_cards() -> List[Dict]:
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def save_cards(cards):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(cards, f, indent=2, ensure_ascii=False)

# ---------- 复习算法 ----------
def update_card(card: Dict, quality: int) -> Dict:
    if quality >= 3:
        if card["repetitions"] == 0:
            card["interval"] = 1
        elif card["repetitions"] == 1:
            card["interval"] = 6
        else:
            card["interval"] = card["interval"] * card.get("ease_factor", 2.5)
        card["repetitions"] += 1
    else:
        card["interval"] = 1
        card["repetitions"] = 0
    card["ease_factor"] = max(1.3, card.get("ease_factor", 2.5) + 0.1 - (5 - quality) * 0.08)
    card["interval"] = min(card["interval"], 60)
    card["next_review"] = (TODAY + timedelta(days=card["interval"])).isoformat()
    return card

def parse_tags(tag_str: str) -> List[str]:
    return [t.strip() for t in tag_str.split(",") if t.strip()]

def format_tags(tags: List[str]) -> str:
    return ", ".join(tags)

def speak_text(text: str):
    if text.strip():
        js = f"""
        <script>
            var utterance = new SpeechSynthesisUtterance({json.dumps(text)});
            utterance.lang = 'zh-CN';
            window.speechSynthesis.speak(utterance);
        </script>
        """
        st.components.v1.html(js, height=0, width=0)
        st.toast(f"🔊 正在朗读：{text[:50]}...", icon="🔊")

# ---------- 今日复习页面 ----------
def show_review_page(cards):
    st.markdown("## 🧠 今日复习")
    need_review = [c for c in cards if c.get("next_review", "2000-01-01") <= TODAY.isoformat()]
    need_review.sort(key=lambda x: (0 if x.get("pinned") else 1, x.get("next_review", "")))
    if not need_review:
        st.success("✨ 太棒了！今天没有待复习的卡片。去添加新卡吧~")
        return
    st.caption(f"今日待复习 {len(need_review)} 张")
    for card in need_review:
        with st.container():
            st.markdown(f'<div class="review-card">', unsafe_allow_html=True)
            col_q, col_pin, col_speak = st.columns([5, 1, 1])
            with col_q:
                st.markdown(f"**❓ {card['question']}**")
            with col_pin:
                if card.get("pinned"):
                    st.markdown("📌")
            with col_speak:
                if st.button("🔊", key=f"speak_q_{card['id']}"):
                    speak_text(card['question'])
            show_ans_key = f"show_ans_{card['id']}"
            if st.button("📖 显示答案", key=f"show_{card['id']}"):
                st.session_state[show_ans_key] = True
            if st.session_state.get(show_ans_key, False):
                st.markdown("**✅ 答案：**")
                st.markdown(card['answer'])
                if st.button("🔊 朗读答案", key=f"speak_a_{card['id']}"):
                    speak_text(card['answer'])
                st.markdown("#### 回忆效果？")
                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("😓 困难", key=f"hard_{card['id']}"):
                        updated = update_card(card, 2)
                        for i, c in enumerate(cards):
                            if c["id"] == card["id"]:
                                cards[i] = updated
                        save_cards(cards)
                        st.session_state[show_ans_key] = False
                        st.rerun()
                with c2:
                    if st.button("👍 良好", key=f"good_{card['id']}"):
                        updated = update_card(card, 3)
                        for i, c in enumerate(cards):
                            if c["id"] == card["id"]:
                                cards[i] = updated
                        save_cards(cards)
                        st.session_state[show_ans_key] = False
                        st.rerun()
                with c3:
                    if st.button("🚀 容易", key=f"easy_{card['id']}"):
                        updated = update_card(card, 4)
                        for i, c in enumerate(cards):
                            if c["id"] == card["id"]:
                                cards[i] = updated
                        save_cards(cards)
                        st.session_state[show_ans_key] = False
                        st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

# ---------- 卡片管理页面 ----------
def show_manage_page(cards):
    st.markdown("## 📇 卡片管理")
    with st.sidebar:
        st.markdown("### 🔍 筛选")
        search = st.text_input("🔎 搜索", value=st.session_state.get("search_keyword", ""))
        st.session_state.search_keyword = search
        all_tags = set()
        for c in cards:
            all_tags.update(c.get("tags", []))
        tag_opts = ["全部"] + sorted(all_tags)
        sel_tag = st.selectbox("🏷️ 标签", tag_opts, index=tag_opts.index(st.session_state.get("filter_tag", "全部")) if st.session_state.get("filter_tag", "全部") in tag_opts else 0)
        st.session_state.filter_tag = sel_tag
        st.markdown("---")
        st.markdown("### 📤 导入/导出")
        if st.button("📥 导出 JSON"):
            json_str = json.dumps(cards, ensure_ascii=False, indent=2)
            st.download_button("下载 backup.json", data=json_str, file_name=f"recall_backup_{user_id}.json", mime="application/json")
        upl = st.file_uploader("导入文件 (JSON/CSV)", type=["json", "csv"])
        if upl:
            if upl.name.endswith(".json"):
                try:
                    new_cards = json.load(upl)
                    if isinstance(new_cards, list):
                        cards.extend(new_cards)
                        save_cards(cards)
                        st.success("导入成功！")
                        st.rerun()
                    else:
                        st.error("JSON 格式错误")
                except:
                    st.error("JSON 解析失败")
            else:
                try:
                    df = pd.read_csv(upl)
                    for _, row in df.iterrows():
                        new_card = {
                            "id": str(uuid.uuid4()),
                            "question": row["question"],
                            "answer": row["answer"],
                            "tags": parse_tags(row.get("tags", "")),
                            "repetitions": 0,
                            "interval": 1.0,
                            "ease_factor": 2.5,
                            "next_review": TODAY.isoformat(),
                            "pinned": False
                        }
                        cards.append(new_card)
                    save_cards(cards)
                    st.success("CSV 导入成功！")
                    st.rerun()
                except Exception as e:
                    st.error(f"CSV 导入失败: {e}")

    with st.expander("✨ 新建卡片", expanded=False):
        with st.form("new_form"):
            q = st.text_input("问题")
            a = st.text_area("答案（支持 Markdown）")
            tags = st.text_input("标签（逗号分隔）")
            pinned = st.checkbox("📌 置顶")
            if st.form_submit_button("创建"):
                if q and a:
                    cards.append({
                        "id": str(uuid.uuid4()),
                        "question": q,
                        "answer": a,
                        "tags": parse_tags(tags),
                        "repetitions": 0,
                        "interval": 1.0,
                        "ease_factor": 2.5,
                        "next_review": TODAY.isoformat(),
                        "pinned": pinned
                    })
                    save_cards(cards)
                    st.success("已添加")
                    st.rerun()

    filtered = cards[:]
    if st.session_state.get("search_keyword"):
        kw = st.session_state.search_keyword.lower()
        filtered = [c for c in filtered if kw in c["question"].lower() or kw in c["answer"].lower() or any(kw in t.lower() for t in c.get("tags", []))]
    if st.session_state.get("filter_tag") and st.session_state.filter_tag != "全部":
        filtered = [c for c in filtered if st.session_state.filter_tag in c.get("tags", [])]

    for card in filtered:
        with st.container():
            st.markdown(f'<div class="review-card" style="padding:1rem;">', unsafe_allow_html=True)
            col1, col2 = st.columns([4, 1])
            with col1:
                pin_mark = "📌 " if card.get("pinned") else ""
                st.markdown(f"**{pin_mark}{card['question']}**")
                st.caption(f"标签：{format_tags(card.get('tags', []))}")
                st.markdown(f"答案预览：{card['answer'][:80]}...")
                st.text(f"下次复习：{card.get('next_review', '未知')}")
            with col2:
                if st.button("🔊", key=f"speak_m_{card['id']}"):
                    speak_text(card['question'])
                if st.button("✏️", key=f"edit_{card['id']}"):
                    st.session_state.edit_id = card['id']
                if st.button("🗑️", key=f"del_{card['id']}"):
                    cards = [c for c in cards if c['id'] != card['id']]
                    save_cards(cards)
                    st.rerun()
                if st.button("📌", key=f"pin_{card['id']}"):
                    card['pinned'] = not card.get('pinned', False)
                    save_cards(cards)
                    st.rerun()
            if st.session_state.get("edit_id") == card['id']:
                with st.form(key=f"edit_{card['id']}"):
                    new_q = st.text_input("问题", value=card['question'])
                    new_a = st.text_area("答案", value=card['answer'])
                    new_tags = st.text_input("标签", value=format_tags(card.get("tags", [])))
                    new_pin = st.checkbox("置顶", value=card.get("pinned", False))
                    if st.form_submit_button("保存"):
                        card['question'] = new_q
                        card['answer'] = new_a
                        card['tags'] = parse_tags(new_tags)
                        card['pinned'] = new_pin
                        save_cards(cards)
                        st.session_state.edit_id = None
                        st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

# ---------- 随机测试页面（修复下一题）----------
def show_random_test(cards):
    st.markdown("## 🎲 随机测试")
    if not cards:
        st.info("还没有卡片，请先去添加。")
        return
    n = st.number_input("抽取数量", min_value=1, max_value=len(cards), value=min(5, len(cards)), step=1)
    if st.button("开始测试", key="start_test"):
        test_cards = random.sample(cards, n)
        st.session_state.test_cards = test_cards
        st.session_state.test_idx = 0
        st.rerun()
    if "test_cards" in st.session_state and st.session_state.test_idx < len(st.session_state.test_cards):
        c = st.session_state.test_cards[st.session_state.test_idx]
        with st.container():
            st.markdown(f'<div class="review-card">', unsafe_allow_html=True)
            st.markdown(f"**{st.session_state.test_idx+1}/{len(st.session_state.test_cards)}**")
            st.markdown(f"### {c['question']}")
            ans_key = f"test_ans_{c['id']}"
            if st.button("显示答案", key=f"show_test_ans_{c['id']}"):
                st.session_state[ans_key] = True
            if st.session_state.get(ans_key, False):
                st.markdown(f"**答案：** {c['answer']}")
                if st.button("下一题", key=f"next_{c['id']}"):
                    st.session_state.test_idx += 1
                    if ans_key in st.session_state:
                        del st.session_state[ans_key]
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)
    elif "test_cards" in st.session_state:
        st.success("🎉 测试完成！")
        del st.session_state.test_cards
        del st.session_state.test_idx
        st.rerun()

# ---------- 统计页面 ----------
def show_stats_page(cards):
    st.markdown("## 📊 统计")
    total = len(cards)
    need = sum(1 for c in cards if c.get("next_review", "2000-01-01") <= TODAY.isoformat())
    mastered = sum(1 for c in cards if c.get("repetitions", 0) >= 2)
    col1, col2, col3 = st.columns(3)
    col1.metric("📚 总卡片", total)
    col2.metric("⏳ 今日待复习", need)
    col3.metric("✅ 掌握中", mastered)
    if cards:
        intervals = [c.get("interval", 0) for c in cards]
        df_int = pd.DataFrame({"间隔天数": intervals})
        st.subheader("📈 间隔分布")
        st.bar_chart(df_int["间隔天数"].value_counts().sort_index())
        all_tags = []
        for c in cards:
            all_tags.extend(c.get("tags", []))
        if all_tags:
            st.subheader("🏷️ 标签分布")
            st.bar_chart(pd.Series(all_tags).value_counts())
        else:
            st.info("暂无标签，可在卡片中添加标签进行统计。")
    else:
        st.info("暂无数据")

# ---------- 主程序 ----------
def main():
    apply_theme()
    cards = load_cards()

    with st.sidebar:
        st.image("https://img.icons8.com/fluency/96/retro-tv.png", width=60)
        st.title("Recall Pro")
        st.caption("全功能 · 间隔重复")
        # 显示当前用户
        st.markdown(f"**当前用户：`{user_id}`**")
        st.markdown("> 如需切换用户，请在URL后添加 `?user=你的用户名`")
        st.markdown("---")
        # 主题切换
        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("🌓"):
                st.session_state.theme = "dark" if st.session_state.theme == "light" else "light"
                st.rerun()
        with col2:
            st.write("暗色模式" if st.session_state.theme == "dark" else "亮色模式")
        st.markdown("---")
        need_review = sum(1 for c in cards if c.get("next_review", "2000-01-01") <= TODAY.isoformat())
        st.info(f"⏰ 今日待复习：{need_review} 张")
        if st.button("🔔 请求通知权限"):
            js_code = f"""
            <script>
            if (Notification.permission === "granted") {{
                new Notification("Recall 提醒", {{ body: "今日待复习 {need_review} 张卡片", icon: "https://img.icons8.com/fluency/96/retro-tv.png" }});
            }} else if (Notification.permission !== "denied") {{
                Notification.requestPermission().then(permission => {{
                    if (permission === "granted") {{
                        new Notification("Recall 提醒", {{ body: "通知已开启！记得每天来复习~", icon: "https://img.icons8.com/fluency/96/retro-tv.png" }});
                    }}
                }});
            }} else {{
                alert("您已拒绝通知权限，请在浏览器设置中开启。");
            }}
            </script>
            """
            st.components.v1.html(js_code, height=0, width=0)
            st.success("已请求通知权限")
        st.markdown("---")
        st.markdown("### 🔊 语音朗读")
        custom_text = st.text_input("输入文字朗读", key="custom_speak")
        if st.button("朗读自定义文本"):
            if custom_text:
                speak_text(custom_text)
        st.markdown("---")
        page = st.radio("导航", ["🏠 今日复习", "📇 卡片管理", "🎲 随机测试", "📊 统计"], label_visibility="collapsed")

    if page == "🏠 今日复习":
        show_review_page(cards)
    elif page == "📇 卡片管理":
        show_manage_page(cards)
    elif page == "🎲 随机测试":
        show_random_test(cards)
    else:
        show_stats_page(cards)

if __name__ == "__main__":
    main()