"""
入库业务逻辑：手动入库 / 订单导入 / 扫码入库
"""
import os
import re
from repository import upsert_component_by_lcsc, add_inbound_record, get_component_by_lcsc, add_component
from config import UPLOAD_FOLDER


def manual_inbound(data):
    lcsc = data.get("lcsc_part_no", "").strip()
    qty = int(data.get("quantity", 0))
    if qty <= 0:
        return None, "数量必须大于0"
    if not data.get("name", "").strip():
        return None, "元件名称不能为空"

    defaults = {
        "name": data["name"].strip(),
        "category": data.get("category", "").strip(),
        "sub_category": data.get("sub_category", "").strip(),
        "footprint": data.get("footprint", "").strip(),
        "manufacturer": data.get("manufacturer", "").strip(),
        "manufacturer_part_no": data.get("manufacturer_part_no", "").strip(),
        "value": data.get("value", "").strip(),
        "specifications": data.get("specifications", "").strip(),
        "location": data.get("location", "").strip(),
        "remark": data.get("remark", "").strip(),
        "warehouse_id": data.get("warehouse_id", ""),
        "quantity": 0,
    }

    if lcsc:
        comp_id, is_new = upsert_component_by_lcsc(lcsc, defaults)
    else:
        comp_id = add_component(**defaults)
        is_new = True

    rid = add_inbound_record(comp_id, qty, source="manual", remark=data.get("remark", ""))
    return rid, None


def parse_order_file(filepath):
    import xlrd
    wb = xlrd.open_workbook(filepath)
    sheet = None
    for sname in wb.sheet_names():
        ws = wb.sheet_by_name(sname)
        for r in range(min(ws.nrows, 20)):
            cells = [str(ws.cell_value(r, c)).strip() for c in range(ws.ncols)]
            if "商品编号" in cells:
                sheet = ws
                header_row = r
                break
        if sheet:
            break
    if not sheet:
        return None, "未找到商品明细表"

    headers = [str(sheet.cell_value(header_row, c)).strip() for c in range(sheet.ncols)]
    col_idx = {h: i for i, h in enumerate(headers)}

    lcsc_idx = col_idx.get("商品编号", -1)
    brand_idx = col_idx.get("品牌", -1)
    mfr_idx = col_idx.get("厂家型号", -1)
    pkg_idx = col_idx.get("封装 ", -1)
    name_idx = col_idx.get("商品名称", -1)
    qty_idx = col_idx.get("订购数量（修改后）", -1)
    price_idx = col_idx.get("商品单价", -1)

    items = []
    for r in range(header_row + 1, sheet.nrows):
        cells = [str(sheet.cell_value(r, c)).strip() for c in range(sheet.ncols)]
        if not cells[0].isdigit():
            continue
        lcsc = cells[lcsc_idx] if lcsc_idx >= 0 else ""
        brand = cells[brand_idx] if brand_idx >= 0 else ""
        mfr = cells[mfr_idx] if mfr_idx >= 0 else ""
        pkg = cells[pkg_idx] if pkg_idx >= 0 else ""
        name = cells[name_idx] if name_idx >= 0 else ""
        qty_str = cells[qty_idx] if qty_idx >= 0 else "0"
        price_str = cells[price_idx] if price_idx >= 0 else "0"

        qty_match = re.search(r"(\d+)", qty_str)
        qty = int(qty_match.group(1)) if qty_match else 0

        price_match = re.search(r"([\d.]+)", price_str.replace("￥",""))
        price = float(price_match.group(1)) if price_match else 0

        items.append({
            "lcsc_part_no": lcsc,
            "name": name.split("  ")[0] if name else "",
            "manufacturer": brand,
            "manufacturer_part_no": mfr,
            "footprint": pkg,
            "specifications": name,
            "quantity": qty,
            "unit_price": round(price, 4),
        })
    return items, None


def order_inbound(filepath, warehouse_id="", category=""):
    items, err = parse_order_file(filepath)
    if err:
        return None, err
    results = []
    for item in items:
        lcsc = item["lcsc_part_no"]
        qty = item["quantity"]
        if not lcsc or qty <= 0:
            continue
        comp_id, is_new = upsert_component_by_lcsc(lcsc, {
            "name": item["name"],
            "manufacturer": item["manufacturer"],
            "manufacturer_part_no": item["manufacturer_part_no"],
            "footprint": item["footprint"],
            "specifications": item["specifications"],
            "quantity": 0,
            "warehouse_id": warehouse_id,
            "category": category,
        })
        rid = add_inbound_record(comp_id, qty, source="order",
                                 order_no=os.path.basename(filepath),
                                 unit_price=item.get("unit_price", 0),
                                 total_amount=round(qty * item.get("unit_price", 0), 2))
        results.append({"lcsc": lcsc, "name": item["name"], "qty": qty, "id": rid})
    return results, None


def scan_inbound(lcsc_no, warehouse_id="", category=""):
    lcsc_no = lcsc_no.strip().upper()
    if not lcsc_no:
        return None, "无效的 LCSC 编号"
    comp = get_component_by_lcsc(lcsc_no)
    if comp:
        comp_id = comp["id"]
    else:
        comp_id, _ = upsert_component_by_lcsc(lcsc_no, {"name": lcsc_no, "quantity": 0, "warehouse_id": warehouse_id, "category": category})
    rid = add_inbound_record(comp_id, 1, source="scan", remark=f"扫码入库 {lcsc_no}")
    return {"id": rid, "comp_id": comp_id, "lcsc": lcsc_no, "is_new": comp is None}, None


def csv_import(filepath, warehouse_id=""):
    import csv
    from repository import upsert_component_by_lcsc, add_component, add_inbound_record, get_all_warehouses
    # Load warehouse name -> id map
    whs = get_all_warehouses()
    wh_map = {w["name"]: w["id"] for w in whs}
    errors = []
    results = []
    with open(filepath, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                lcsc = row.get("LCSC编号", "").strip()
                name = row.get("名称", "").strip()
                if not name:
                    continue
                wh_name = row.get("仓库", "").strip()
                wh_id = warehouse_id if warehouse_id else wh_map.get(wh_name, "")
                data = {
                    "name": name,
                    "lcsc_part_no": lcsc,
                    "category": row.get("分类", "").strip(),
                    "sub_category": row.get("子分类", "").strip(),
                    "footprint": row.get("封装", "").strip(),
                    "manufacturer": row.get("品牌", "").strip(),
                    "manufacturer_part_no": row.get("厂家型号", "").strip(),
                    "value": row.get("参数值", "").strip(),
                    "location": row.get("位置", "").strip(),
                    "remark": row.get("备注", "").strip(),
                    "specifications": row.get("详细描述", "").strip(),
                    "warehouse_id": wh_id,
                    "quantity": 0,
                }
                cid = add_component(**data)
                try:
                    qty = int(row.get("库存", "0"))
                except:
                    qty = 0
                if qty:
                    add_inbound_record(cid, qty, source="csv", remark="CSV批量导入")
                results.append({"cid": cid, "name": name})
            except Exception as e:
                errors.append(str(e))
    return results, errors
