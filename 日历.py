import streamlit as st
import pandas as pd
from datetime import date, timedelta
import calendar
import holidays
import os

# --- 页面配置 ---
st.set_page_config(layout="wide", page_title="产品下单日历")
st.title("产品下单日历生成器")
st.markdown("---")

# 直接在 Python 代码中注入 CSS 样式
st.markdown("""
<style>
/* 缩小主内容区域宽度 */
.reportview-container .main .block-container{
    max-width: 1000px;
}

/* 调整侧边栏的宽度 */
.st-emotion-cache-1cypcdb {
    max-width: 300px;
}

/* 日历整体容器样式 */
#calendar-section {
    max-width: 800px;
    margin: auto;
}

/* 日历单元格的样式 */
.calendar-cell {
    background-color: transparent; /* 取消背景色 */
    border: 1px solid #e0e0e0; /* 增加边框 */
    border-radius: 5px;
    padding: 10px;
    box-shadow: 1px 1px 3px rgba(0,0,0,0.1);
    display: flex;
    flex-direction: column;
    height: auto;
    min-height: 120px;
}

/* 日期文本样式 */
.date-text {
    font-weight: bold !important;
    color: black !important;
    font-size: 1.2em !important;
    margin-bottom: 8px !important;
}

/* 其他信息文本（如“申购”）样式 */
.info-text {
    font-weight: bold !important;
    color: black !important;
    font-size: 1.0em;
    margin: 4px 0 !important;
}

/* 产品名称标签的样式 */
.product-label {
    font-weight: bold !important;
    color: black !important;
    font-size: 0.9em;
    margin-bottom: 4px;
    word-wrap: break-word; /* 允许自动换行 */
}

/* 侧边栏输入框的宽度 */
.st-emotion-cache-s1h5x2 {
    flex-grow: 1;
}
</style>
""", unsafe_allow_html=True)


# --- 产品列表及默认开放日 ---
products_with_defaults = {
    "金稳1号": [5], "金稳2号": [25], "金稳3号": [15], "金稳5号": [5],
    "金稳6号": [20], "金衡1号": [15], "金进1号": [25], "相对价值1号": [15],
    "相对价值2号": [15], "多元化1号": [15], "量化股票1号": [15],
    "量化股票2号": [8, 29], "量化股票3号": [5], "量化股票5号": [15],
    "量化股票6号": [20], "量化股票7号": [5],
}
products = list(products_with_defaults.keys())

# --- 获取中国节假日 ---
cn_holidays = holidays.China()

def is_trading_day(day):
    """检查一个日期是否为交易日（非周末且非节假日）"""
    return day not in cn_holidays and day.weekday() < 5

# --- 交互式组件（左侧栏） ---
st.sidebar.header("配置选项")

current_year = date.today().year
current_month = date.today().month
selected_year = st.sidebar.selectbox("选择年份", range(current_year - 2, current_year + 3), index=2)
selected_month = st.sidebar.selectbox("选择月份", range(1, 13), index=current_month - 1, format_func=lambda x: f"{x:02d}月")

first_day_of_month = date(selected_year, selected_month, 1)
last_day_of_month = first_day_of_month + timedelta(days=calendar.monthrange(selected_year, selected_month)[1] - 1)

st.sidebar.markdown("### 1. 选择要展示的产品")
st.sidebar.markdown("---")
selected_products = st.sidebar.multiselect(
    "勾选产品以在日历和表格中显示",
    products,
    default=products
)

st.sidebar.markdown("### 2. 设定产品开放日和剩余数量")
st.sidebar.markdown("---")

open_dates_dict = {}
remaining_quantities = {}
for product in selected_products:
    st.sidebar.markdown(f"**{product}**")
    
    # 使用 columns 将两个输入框并排显示，并调整比例
    col1, col2 = st.sidebar.columns([3, 2])
    with col1:
        default_days = products_with_defaults.get(product, [])
        default_value = ", ".join(map(str, default_days))
        open_dates_input = st.text_input(
            "开放日",
            value=default_value,
            key=f"open_dates_{product}"
        )
        try:
            days = [int(d.strip()) for d in open_dates_input.split(',') if d.strip()]
            open_dates_dict_temp = open_dates_dict.get(product, [])
            open_dates_dict_temp.extend([day for day in days if 1 <= day <= 31])
            open_dates_dict_temp = sorted(list(set(open_dates_dict_temp)))
            open_dates_dict.update({product: open_dates_dict_temp})
        except (ValueError, IndexError):
            st.error(f"**{product}** 开放日输入格式有误")

    with col2:
        remaining = st.text_input("剩余数量", key=f"remaining_{product}")
        if remaining:
            remaining_quantities.update({product: f"({remaining}+)"})
    
    st.sidebar.markdown("---")


# --- 核心计算逻辑 ---
def calculate_trading_dates(open_date_obj, product_name):
    if not open_date_obj:
        return None, None, None, None
    final_open_date = open_date_obj
    if not is_trading_day(final_open_date):
        if product_name == "量化股票2号":
            while not is_trading_day(final_open_date):
                final_open_date -= timedelta(days=1)
        else:
            while not is_trading_day(final_open_date):
                final_open_date += timedelta(days=1)

    purchase_dates = []
    redemption_dates = []
    working_day_count = 0
    day_offset = 1
    while working_day_count < 5:
        date_to_check = final_open_date - timedelta(days=day_offset)
        if is_trading_day(date_to_check):
            purchase_dates.append(date_to_check.strftime("%Y-%m-%d"))
            if working_day_count < 3:
                redemption_dates.append(date_to_check.strftime("%Y-%m-%d"))
            working_day_count += 1
        day_offset += 1
    purchase_dates.reverse()
    redemption_dates.reverse()
    return open_date_obj.strftime('%Y-%m-%d'), final_open_date.strftime('%Y-%m-%d'), purchase_dates, redemption_dates

# --- 生成数据 ---
calendar_data = {}
table_data = []

all_days_in_month = {
    first_day_of_month + timedelta(days=i)
    for i in range((last_day_of_month - first_day_of_month).days + 1)
}

for day in all_days_in_month:
    calendar_data.setdefault(day.strftime('%Y-%m-%d'), {'申购': []})

next_month_date = first_day_of_month.replace(day=28) + timedelta(days=4)
next_month = next_month_date.month
next_year = next_month_date.year

for product in selected_products:
    open_day_numbers = open_dates_dict.get(product, [])
    if open_day_numbers:
        for day_number in open_day_numbers:
            try:
                current_month_open_date = date(selected_year, selected_month, day_number)
                original_open_date, final_open_date_str, purchase_dates, redemption_dates = calculate_trading_dates(current_month_open_date, product)

                table_data.append({
                    "产品名称": product, "开放日（原始）": original_open_date,
                    "开放日（T，调整后）": final_open_date_str,
                    "申购日期 (T-5 到 T-1)": ", ".join(purchase_dates),
                    "赎回日期 (T-5 到 T-3)": ", ".join(redemption_dates)
                })
                for p_date_str in purchase_dates:
                    p_date = pd.to_datetime(p_date_str).date()
                    if p_date.month == selected_month:
                        calendar_data.setdefault(p_date_str, {'申购': []})
                        calendar_data.get(p_date_str, {'申购': []})['申购'].append(product)
            except ValueError:
                pass

            try:
                next_month_open_date = date(next_year, next_month, day_number)
                _, _, purchase_dates, _ = calculate_trading_dates(next_month_open_date, product)
                for p_date_str in purchase_dates:
                    p_date = pd.to_datetime(p_date_str).date()
                    if p_date.month == selected_month:
                        calendar_data.setdefault(p_date_str, {'申购': []})
                        calendar_data.get(p_date_str, {'申购': []})['申购'].append(product)
            except ValueError:
                pass

# --- 绘制日历 ---
st.header(f"{selected_year}年{selected_month}月下单日历")

st.markdown('<div id="calendar-section">', unsafe_allow_html=True)
cal = calendar.Calendar()
month_days = cal.monthdatescalendar(selected_year, selected_month)

col_headers = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
cols = st.columns(7)
for i, header in enumerate(col_headers):
    with cols[i]:
        st.subheader(header)

for week in month_days:
    cols = st.columns(7)
    for i, day in enumerate(week):
        with cols[i]:
            if day.month == selected_month:
                day_str = day.strftime('%Y-%m-%d')
                
                html_content = f'<div class="calendar-cell">'
                html_content += f'<p class="date-text">{day.day}</p>'
                
                if not is_trading_day(day):
                    html_content += "<p class='info-text'>非交易日</p>"
                else:
                    events = calendar_data.get(day_str)
                    if events and events['申购']:
                        for prod in sorted(list(set(events['申购']))):
                            display_name = prod
                            if prod in remaining_quantities:
                                display_name += f" {remaining_quantities.get(prod, '')}"
                            html_content += f"<p class='product-label'>{display_name}</p>"
                
                html_content += '</div>'
                st.markdown(html_content, unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)


# --- 绘制表格 ---
st.markdown("---")
st.header("下单日期明细")

if table_data:
    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True)
else:
    st.info("请在左侧栏选择产品并设定开放日，以生成详细表格。")