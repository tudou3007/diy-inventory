import os
import json
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
from models import init_db
from config import SECRET_KEY, UPLOAD_FOLDER
from repository import (update_component,
                        get_all_components, get_component_by_id,
                        get_component_by_lcsc, get_all_records,
                        get_stats, search_components,
                        soft_delete_component, restore_component, get_deleted_components, get_deleted_components,
                        get_all_warehouses, add_warehouse, delete_warehouse)
from services.inbound import manual_inbound, order_inbound, scan_inbound, csv_import
from services.outbound import manual_outbound, bom_compare, bom_bulk_outbound
from services.params import get_filterable_categories
from services.search import get_filter_options
from repository import get_all_components

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# 初始化数据库
init_db()


# ─── 首页：器件总览 ───

@app.route("/")
def index():
    return redirect(url_for("components_page"))

@app.route("/components")
def components_page():
    keyword = request.args.get("keyword", "")
    category = request.args.get("category", "")
    sub_category = request.args.get("sub_category", "")
    footprint = request.args.get("footprint", "")
    lcsc_no = request.args.get("lcsc_no", "")
    warehouse_id = request.args.get("warehouse_id", "")
    filter_opts = get_filter_options()
    cat_sub = request.args.get("cat_sub", "")
    if any([keyword, category, sub_category, footprint, lcsc_no, warehouse_id]):
        components = search_components(
            keyword=keyword, category=category,
            sub_category=sub_category, footprint=footprint,
            lcsc_no=lcsc_no, warehouse_id=warehouse_id)
    else:
        if warehouse_id:
            components = search_components(warehouse_id=warehouse_id)
        else:
            components = get_all_components()

    warehouses = get_all_warehouses()
    stats = get_stats()
    return render_template("index.html", components=components,
                           filters=filter_opts, stats=stats, warehouses=warehouses,
                           q=request.args)

@app.route("/warehouses", methods=["GET", "POST"])
def warehouse_page():
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "add":
            name = request.form.get("name", "").strip()
            if name:
                wid, err = add_warehouse(name, request.form.get("desc", ""))
                if err:
                    flash(f"创建仓库失败：{err}", "error")
                else:
                    flash(f"仓库「{name}」已创建", "success")
        elif action == "delete":
            wid = request.form.get("wid", "")
            if wid:
                delete_warehouse(int(wid))
                flash("仓库已删除，仓库内的器件已放入回收站", "success")
    warehouses = get_all_warehouses()
    return render_template("warehouses.html", warehouses=warehouses)

    return redirect(url_for("components_page"))

# ─── 入库 ───

@app.route("/inbound", methods=["GET", "POST"])
def inbound():
    if request.method == "POST":
        action = request.form.get("action", "manual")
        # Check warehouses exist before processing
        whs = get_all_warehouses()
        if not whs:
            flash("请先创建仓库再进行入库操作", "error")
            return redirect(url_for("warehouse_page"))

        if action == "manual":
            data = {
                "name": request.form.get("name", ""),
                "lcsc_part_no": request.form.get("lcsc_part_no", ""),
                "category": request.form.get("category", ""),
                "sub_category": request.form.get("sub_category", ""),
                "footprint": request.form.get("footprint", ""),
                "manufacturer": request.form.get("manufacturer", ""),
                "manufacturer_part_no": request.form.get("manufacturer_part_no", ""),
                "value": request.form.get("value", ""),
                "specifications": request.form.get("specifications", ""),
                "quantity": request.form.get("quantity", 1),
                "location": request.form.get("location", ""),
                "remark": request.form.get("remark", ""),
                "warehouse_id": request.form.get("warehouse_id", ""),
            }
            rid, err = manual_inbound(data)
            if err:
                flash(f"入库失败：{err}", "error")
            else:
                flash("手动入库成功", "success")

        elif action == "order":
            file = request.files.get("order_file")
            if not file or not file.filename:
                flash("请上传订单文件", "error")
            else:
                path = os.path.join(UPLOAD_FOLDER, file.filename)
                file.save(path)
                results, err = order_inbound(path, request.form.get("warehouse_id", ""), request.form.get("category", ""))
                if err:
                    flash(f"订单入库失败：{err}", "error")
                else:
                    flash(f"订单入库成功，共导入 {len(results)} 种器件", "success")

        elif action == "scan":
            lcsc_no = request.form.get("scan_code", "").strip()
            if not lcsc_no:
                flash("请输入或扫描 LCSC 编号", "error")
            else:
                result, err = scan_inbound(lcsc_no, request.form.get("warehouse_id", ""), request.form.get("category", ""))
                if err:
                    flash(f"扫码入库失败：{err}", "error")
                else:
                    tag = "新增" if result["is_new"] else "库存+1"
                    flash(f"扫码入库成功：{result['lcsc']}（{tag}）", "success")

        elif action == "csv_import":
            file = request.files.get("csv_file")
            if not file or not file.filename:
                flash("请上传 CSV 文件", "error")
            else:
                path = os.path.join(UPLOAD_FOLDER, file.filename)
                file.save(path)
                results, errors = csv_import(path, request.form.get("warehouse_id", ""))
                msg = f"CSV 导入完成，成功 {len(results)} 种"
                if errors:
                    msg += f"，失败 {len(errors)} 行：{errors[0][:60]}"
                    flash(msg, "warning")
                else:
                    flash(msg, "success")

        return redirect(url_for("inbound"))

    categories = get_filterable_categories()
    warehouses = get_all_warehouses()
    return render_template("inbound.html", warehouses=warehouses, categories=categories)


# ─── 出库 ───

@app.route("/outbound", methods=["GET", "POST"])
def outbound():
    if request.method == "POST":
        action = request.form.get("action", "manual")

        if action == "manual":
            comp_id = request.form.get("component_id", "")
            qty = request.form.get("quantity", 1)
            remark = request.form.get("remark", "")
            if not comp_id:
                flash("请选择要出库的器件", "error")
            else:
                rid, err = manual_outbound(comp_id, qty, remark)
                if err:
                    flash(f"出库失败：{err}", "error")
                else:
                    flash("出库成功", "success")

        elif action == "bom_compare":
            file = request.files.get("bom_file")
            if not file or not file.filename:
                flash("请上传 BOM 文件", "error")
            else:
                path = os.path.join(UPLOAD_FOLDER, file.filename)
                file.save(path)
                report, err = bom_compare(path)
                if err:
                    flash(f"BOM 解析失败：{err}", "error")
                else:
                    comps = get_all_components()
                    return render_template("outbound.html", bom_report=report,
                                           bom_file=file.filename, components=comps,
                                           active_tab="bom")

        elif action == "bom_confirm":
            bom_file = request.form.get("bom_file", "")
            path = os.path.join(UPLOAD_FOLDER, bom_file) if bom_file else ""
            if not os.path.exists(path):
                flash("BOM 文件不存在，请重新上传", "error")
            else:
                result, err = bom_bulk_outbound(path)
                if err:
                    flash(f"批量出库失败：{err}", "error")
                else:
                    s = result["success"]
                    f = result["failed"]
                    msg = f"批量出库完成：成功 {len(s)} 项"
                    if f:
                        msg += f"，失败 {len(f)} 项"
                    flash(msg, "success" if not f else "warning")

        return redirect(url_for("outbound"))

    comps = get_all_components()
    warehouses = get_all_warehouses()
    tab = request.args.get("tab", "manual")
    return render_template("outbound.html", bom_report=None, components=comps, warehouses=warehouses, active_tab=tab)


# ─── 出入库记录 ───

@app.route("/records")
def records():
    all_records = get_all_records()
    return render_template("records.html", records=all_records)


# ─── API 接口（前端动态调用） ───

@app.route("/api/components")
def api_components():
    keyword = request.args.get("q", "")
    if keyword:
        comps = search_components(keyword=keyword)
    else:
        comps = get_all_components()
    return jsonify(comps)


@app.route("/api/component/<lcsc>")
def api_component_by_lcsc(lcsc):
    comp = get_component_by_lcsc(lcsc)
    if not comp:
        # 按 LCSC 编号搜索
        comps = search_components(lcsc_no=lcsc)
        return jsonify(comps[0] if comps else None)
    return jsonify(comp)


@app.route("/api/scan/<lcsc>")
def api_scan(lcsc):
    result, err = scan_inbound(lcsc)
    if err:
        return jsonify({"error": err}), 400
    return jsonify(result)


# ─── 回收站 ───

@app.route("/recycle_bin")
def recycle_bin():
    components = get_deleted_components()
    return render_template("recycle_bin.html", components=components)


@app.route("/component/<int:cid>/restore", methods=["POST"])
def restore_component_route(cid):
    comp = get_component_by_id(cid)
    if not comp:
        flash("器件不存在", "error")
    else:
        restore_component(cid)
        flash("已恢复器件：" + comp["name"], "success")
    return redirect(url_for("recycle_bin"))


@app.route("/component/<int:cid>/update_warehouse", methods=["POST"])
def update_component_warehouse(cid):
    wh_id = request.form.get("warehouse_id", "")
    comp = get_component_by_id(cid)
    if comp:
        from models import get_connection
        conn = get_connection()
        conn.execute("UPDATE components SET warehouse_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (wh_id if wh_id else None, cid))
        conn.commit()
        conn.close()
        flash("已更新仓库", "success")
    return redirect(request.referrer or url_for("components_page"))

@app.route("/component/<int:cid>/edit", methods=["GET", "POST"])
def edit_component(cid):
    comp = get_component_by_id(cid)
    if not comp:
        flash("器件不存在", "error")
        return redirect(url_for("components_page"))
    if request.method == "POST":
        update_component(cid,
            name=request.form.get("name", "").strip(),
            lcsc_part_no=request.form.get("lcsc_part_no", "").strip(),
            category=request.form.get("category", "").strip(),
            footprint=request.form.get("footprint", "").strip(),
            manufacturer=request.form.get("manufacturer", "").strip(),
            manufacturer_part_no=request.form.get("manufacturer_part_no", "").strip(),
            value=request.form.get("value", "").strip(),
            specifications=request.form.get("specifications", "").strip(),
            location=request.form.get("location", "").strip(),
            remark=request.form.get("remark", "").strip(),
        )
        return redirect(url_for("components_page"))
    warehouses = get_all_warehouses()
    categories = get_filterable_categories()
    return render_template("edit_component.html", comp=comp, warehouses=warehouses, categories=categories)


@app.route("/component/<int:cid>/delete", methods=["POST"])
def delete_component(cid):
    comp = get_component_by_id(cid)
    if not comp:
        flash("器件不存在", "error")
    else:
        soft_delete_component(cid)
        flash(f"已删除器件：{comp['name']}（记录已保留）", "success")
    return redirect(url_for("components_page"))

@app.route("/export")
def export_components():
    import csv, io
    comps = get_all_components()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["名称","LCSC编号","分类","封装","品牌","厂家型号","参数值","库存","仓库","位置","备注","详细描述"])
    for c in comps:
        row = [c.get("name",""),c.get("lcsc_part_no",""),c.get("category",""),c.get("footprint",""),c.get("manufacturer",""),c.get("manufacturer_part_no",""),c.get("value",""),c.get("quantity",0),c.get("warehouse_name",""),c.get("location",""),c.get("remark",""),c.get("specifications","")]
        writer.writerow(row)
    import codecs
    data = codecs.BOM_UTF8 + output.getvalue().encode('utf-8')
    return Response(data, mimetype='text/csv; charset=utf-8', headers={'Content-Disposition': 'attachment; filename=inventory_export.csv'})
@app.route("/component/<int:cid>/quick_outbound", methods=["POST"])
def quick_outbound(cid):
    qty = request.form.get("quantity", 1)
    try: qty = int(qty)
    except: qty = 1
    comp = get_component_by_id(cid)
    if comp and qty >= comp["quantity"]:
        from models import get_connection
        conn = get_connection()
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("DELETE FROM components WHERE id=?", (cid,))

        conn.commit()
        conn.close()
        flash("已全部出库，删除", "success")
    else:
        rid, err = manual_outbound(cid, qty, "快速出库")
        if err:
            flash(f"出库失败：{err}", "error")
        else:
            flash("出库成功", "success")
    return redirect(url_for("components_page"))

@app.route("/component/<int:cid>/permanent_delete", methods=["POST"])
def permanent_delete_component_route(cid):
    from repository import permanent_delete_component
    comp = get_component_by_id(cid)
    if comp:
        permanent_delete_component(cid)
        flash(f"已彻底删除：{comp["name"]}")
    return redirect(url_for("recycle_bin"))


# ─── 启动 ───

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
