"""
筛选搜索逻辑
"""
from repository import search_components, get_all_categories, get_all_sub_categories, get_all_components
from services.params import get_filterable_categories, get_subcategories, get_subcategories


def advanced_search(params):
    """
    多条件筛选：
    - keyword: 名称/参数关键词
    - category: 一级分类
    - sub_category: 二级分类
    - footprint: 封装
    - lcsc_no: LCSC 编号
    - value_min / value_max: 值范围（文本匹配，如 "100nF" -> "0.1uF"）
    """
    return search_components(
        keyword=params.get("keyword", ""),
        category=params.get("category", ""),
        sub_category=params.get("sub_category", ""),
        footprint=params.get("footprint", ""),
        lcsc_no=params.get("lcsc_no", ""),
    )


def get_filter_options():
    """获取筛选下拉选项"""
    db_cats = get_all_categories()
    all_cats = get_filterable_categories()
    # Merge: show params categories first, then any extra from DB
    merged = list(dict.fromkeys(all_cats + db_cats))
    merged = list(dict.fromkeys(all_cats + ["\u5176\u4ed6"] + db_cats))
    return {
        "categories": merged,
        "sub_categories": get_all_sub_categories(),
    }


def bom_stock_compare(items):
    """给定 BOM 项列表，与库存对比，返回对比结果"""
    from services.outbound import bom_compare
    from services.outbound import parse_bom_file
    # items 已是从 BOM 解析出来的列表
    all_comps = get_all_components()
    stock_map = {}
    for c in all_comps:
        if c["lcsc_part_no"]:
            stock_map[c["lcsc_part_no"].upper()] = c
    results = []
    for item in items:
        lcsc = item.get("lcsc_part_no", "").upper()
        stock = stock_map.get(lcsc)
        if stock:
            qty = stock["quantity"]
            needed = item["quantity"]
            if qty >= needed:
                status = "充足"
            else:
                status = "不足"
        else:
            qty = 0
            status = "缺失"
        results.append({**item, "stock_qty": qty, "status": status})
    return results
