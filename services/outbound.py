import re
from repository import (get_component_by_id, get_component_by_lcsc,
                        add_outbound_record, get_all_components)


def manual_outbound(component_id, quantity, remark=""):
    qty = int(quantity)
    if qty <= 0:
        return None, "出库数量必须大于0"
    rid, err = add_outbound_record(component_id, qty, purpose="manual", remark=remark)
    return rid, err


def parse_bom_file(filepath):
    import openpyxl
    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    header_row = None
    headers = []
    for r in range(1, min(ws.max_row + 1, 10)):
        vals = [str(ws.cell(r, c).value or "").strip() for c in range(1, ws.max_column + 1)]
        if "Comment" in vals or "Supplier Part" in vals:
            header_row = r
            headers = vals
            break
    if header_row is None:
        return None, "未找到 BOM 表头"

    def col(name):
        for i, h in enumerate(headers):
            if h == name:
                return i
        return -1

    comment_idx = col("Comment")
    qty_idx = col("Quantity")
    fp_idx = col("Footprint")
    mfr_part_idx = col("Manufacturer Part")
    mfr_idx = col("Manufacturer")
    supplier_idx = col("Supplier Part")
    supplier_name_idx = col("Supplier")
    cat_idx = col("Primary Category")

    items = []
    for r in range(header_row + 1, ws.max_row + 1):
        vals = [str(ws.cell(r, c).value or "").strip() for c in range(1, ws.max_column + 1)]
        if not vals[0].isdigit():
            continue
        qty = int(vals[qty_idx]) if qty_idx >= 0 and vals[qty_idx].isdigit() else 1
        lcsc = vals[supplier_idx] if supplier_idx >= 0 else ""
        name = vals[comment_idx] if comment_idx >= 0 else ""
        items.append({
            "name": name,
            "quantity": qty,
            "lcsc_part_no": lcsc,
            "footprint": vals[fp_idx] if fp_idx >= 0 else "",
            "manufacturer_part_no": vals[mfr_part_idx] if mfr_part_idx >= 0 else "",
            "manufacturer": vals[mfr_idx] if mfr_idx >= 0 else "",
            "supplier": vals[supplier_name_idx] if supplier_name_idx >= 0 else "",
            "category": vals[cat_idx] if cat_idx >= 0 else "",
        })
    return items, None


def bom_compare(filepath):
    items, err = parse_bom_file(filepath)
    if err:
        return None, err
    all_comps = get_all_components()
    stock_map = {}
    for c in all_comps:
        if c["lcsc_part_no"]:
            stock_map[c["lcsc_part_no"].upper()] = c
    report = []
    for item in items:
        lcsc = item["lcsc_part_no"].upper() if item["lcsc_part_no"] else ""
        req_qty = item["quantity"]
        stock = None
        if lcsc and lcsc in stock_map:
            stock = stock_map[lcsc]
        elif item["name"]:
            for c in all_comps:
                if item["name"].lower() in c["name"].lower():
                    stock = c
                    lcsc = c["lcsc_part_no"] or ""
                    break
        if stock:
            stock_qty = stock["quantity"]
            if stock_qty >= req_qty:
                status = "充足"
                status_icon = chr(0x2705)
            else:
                status = "不足"
                status_icon = chr(0x26A0) + chr(0xFE0F)
        else:
            stock_qty = 0
            status = "缺失"
            status_icon = chr(0x274C)
        report.append({"item": item, "stock_qty": stock_qty, "status": status, "status_icon": status_icon, "stock_component": stock, "matched_lcsc": lcsc})
    return report, None


def bom_bulk_outbound(filepath):
    report, err = bom_compare(filepath)
    if err:
        return None, err
    success = []
    failed = []
    for r in report:
        if r["status"] == "缺失" or r["status"] == "不足":
            failed.append({"name": r["item"]["name"], "reason": r["status"]})
            continue
        comp = r["stock_component"]
        if not comp:
            failed.append({"name": r["item"]["name"], "reason": "未匹配到库存器件"})
            continue
        rid, err2 = add_outbound_record(comp["id"], r["item"]["quantity"],
                                         purpose="bom", bom_file=filepath,
                                         project_name=filepath.split("\\")[-1].split("/")[-1])
        if err2:
            failed.append({"name": comp["name"], "reason": err2})
        else:
            success.append({"name": comp["name"], "qty": r["item"]["quantity"], "id": rid})
    return {"success": success, "failed": failed}, None
