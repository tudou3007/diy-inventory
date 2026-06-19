"""
Repository pattern — 数据访问层。
后续迁移 NAS 换数据库，只需在此文件内切换实现，业务代码不动。
"""
from models import get_connection


# ─── Components ───

def get_all_components():
    conn = get_connection()
    rows = conn.execute("SELECT c.*, w.name as warehouse_name FROM components c LEFT JOIN warehouses w ON c.warehouse_id=w.id WHERE c.status='active' ORDER BY c.updated_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_deleted_components():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM components WHERE status='deleted' ORDER BY updated_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_component_by_id(cid):
    conn = get_connection()
    row = conn.execute("SELECT * FROM components WHERE id=?", (cid,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_component_by_lcsc(lcsc):
    conn = get_connection()
    row = conn.execute("SELECT * FROM components WHERE lcsc_part_no=?", (lcsc,)).fetchone()
    conn.close()
    return dict(row) if row else None

def search_components(keyword="", category="", sub_category="", footprint="",
                       value_min="", value_max="", lcsc_no="", warehouse_id=""):
    conn = get_connection()
    sql = "SELECT c.*, w.name as warehouse_name FROM components c LEFT JOIN warehouses w ON c.warehouse_id=w.id WHERE c.status='active'"
    params = []

    if keyword:
        sql += " AND (c.name LIKE ? OR c.specifications LIKE ? OR c.remark LIKE ?)"
        like = f"%{keyword}%"
        params.extend([like, like, like])
    if category:
        sql += " AND c.category=?"
        params.append(category)
    if sub_category:
        sql += " AND c.sub_category=?"
        params.append(sub_category)
    if footprint:
        sql += " AND c.footprint LIKE ?"
        params.append(f"%{footprint}%")
    if warehouse_id == "0":
        sql += " AND (c.warehouse_id IS NULL OR c.warehouse_id = '' OR c.warehouse_id = 0)"
    elif warehouse_id:
        sql += " AND c.warehouse_id=?"
        params.append(int(warehouse_id))
    if lcsc_no:
        sql += " AND c.lcsc_part_no LIKE ?"
        params.append(f"%{lcsc_no}%")

    sql += " ORDER BY updated_at DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def add_component(**kw):
    conn = get_connection()
    keys = ["lcsc_part_no","name","category","sub_category","footprint",
            "manufacturer","manufacturer_part_no","value","specifications",
            "quantity","location","remark","warehouse_id"]
    fields = {k: kw.get(k, "") for k in keys}
    fields["quantity"] = int(fields["quantity"]) if str(fields["quantity"]).isdigit() else 0
    wh = fields.get("warehouse_id")
    if wh and str(wh).isdigit():
        fields["warehouse_id"] = int(wh)
    else:
        fields["warehouse_id"] = ""
    cur = conn.execute("""INSERT INTO components (lcsc_part_no,name,category,sub_category,
        footprint,manufacturer,manufacturer_part_no,value,specifications,
        quantity,location,remark,warehouse_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        tuple(fields[k] for k in keys))
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid

def update_component(cid, **kw):
    conn = get_connection()
    allowed = ["name","category","sub_category","footprint","manufacturer",
               "manufacturer_part_no","value","specifications","quantity",
               "location","remark","lcsc_part_no"]
    sets = []
    vals = []
    for k, v in kw.items():
        if k in allowed:
            sets.append(f"{k}=?")
            vals.append(v)
    if not sets:
        conn.close()
        return
    sets.append("updated_at=CURRENT_TIMESTAMP")
    vals.append(cid)
    conn.execute(f"UPDATE components SET {', '.join(sets)} WHERE id=?", vals)
    conn.commit()
    conn.close()

def upsert_component_by_lcsc(lcsc, defaults=None):
    """按 LCSC 编号查询，存在则更新，不存在则创建。返回 (component_id, is_new)"""
    existing = get_component_by_lcsc(lcsc)
    if existing:
        if defaults:
            update_component(existing["id"], **defaults)
            existing.update(defaults)
        return existing["id"], False
    else:
        data = defaults or {}
        data["lcsc_part_no"] = lcsc
        cid = add_component(**data)
        return cid, True

def get_all_categories():
    conn = get_connection()
    rows = conn.execute("SELECT DISTINCT category FROM components WHERE category!='' ORDER BY category").fetchall()
    conn.close()
    return [r["category"] for r in rows]

def get_all_sub_categories():
    conn = get_connection()
    rows = conn.execute("SELECT DISTINCT sub_category FROM components WHERE sub_category!='' ORDER BY sub_category").fetchall()
    conn.close()
    return [r["sub_category"] for r in rows]


# ─── Inbound Records ───

def add_inbound_record(component_id, quantity, source="manual", order_no="",
                       unit_price=0, total_amount=0, remark=""):
    conn = get_connection()
    cur = conn.execute("""INSERT INTO inbound_records
        (component_id,quantity,source,order_no,unit_price,total_amount,remark)
        VALUES (?,?,?,?,?,?,?)""",
        (component_id, quantity, source, order_no, unit_price, total_amount, remark))
    rid = cur.lastrowid
    # 更新库存
    conn.execute("UPDATE components SET quantity=quantity+?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (quantity, component_id))
    conn.commit()
    conn.close()
    return rid

def get_inbound_records(limit=200):
    conn = get_connection()
    rows = conn.execute("""SELECT r.*, c.name as comp_name, c.lcsc_part_no
        FROM inbound_records r LEFT JOIN components c ON r.component_id=c.id
        ORDER BY r.inbound_at DESC LIMIT ?""", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Outbound Records ───

def add_outbound_record(component_id, quantity, purpose="manual", bom_file="",
                        project_name="", remark=""):
    conn = get_connection()
    # 检查库存
    comp = conn.execute("SELECT quantity FROM components WHERE id=?", (component_id,)).fetchone()
    if not comp or comp["quantity"] < quantity:
        conn.close()
        return None, "库存不足"
    cur = conn.execute("""INSERT INTO outbound_records
        (component_id,quantity,purpose,bom_file,project_name,remark)
        VALUES (?,?,?,?,?,?)""",
        (component_id, quantity, purpose, bom_file, project_name, remark))
    rid = cur.lastrowid
    conn.execute("UPDATE components SET quantity=quantity-?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (quantity, component_id))
    conn.commit()
    conn.close()
    return rid, None

def get_outbound_records(limit=200):
    conn = get_connection()
    rows = conn.execute("""SELECT r.*, c.name as comp_name, c.lcsc_part_no
        FROM outbound_records r LEFT JOIN components c ON r.component_id=c.id
        ORDER BY r.outbound_at DESC LIMIT ?""", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_records(limit=300):
    conn = get_connection()
    rows = conn.execute("""SELECT 'in' as type, r.id, r.component_id, r.quantity,
        r.source as method, r.inbound_at as ts, r.remark,
        c.name as comp_name, c.lcsc_part_no
        FROM inbound_records r LEFT JOIN components c ON r.component_id=c.id
        UNION ALL
        SELECT 'out' as type, r.id, r.component_id, r.quantity,
        r.purpose as method, r.outbound_at as ts, r.remark,
        c.name as comp_name, c.lcsc_part_no
        FROM outbound_records r LEFT JOIN components c ON r.component_id=c.id
        ORDER BY ts DESC LIMIT ?""", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Statistics ───

def get_stats():
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) as c FROM components WHERE status='active'").fetchone()["c"]
    total_qty = conn.execute("SELECT COALESCE(SUM(quantity),0) as c FROM components WHERE status='active'").fetchone()["c"]
    conn.close()
    return {"total_types": total, "total_quantity": total_qty}
def soft_delete_component(cid):
    conn = get_connection()
    conn.execute("UPDATE components SET status='deleted', updated_at=CURRENT_TIMESTAMP WHERE id=?", (cid,))
    conn.commit()
    conn.close()

def restore_component(cid):
    conn = get_connection()
    conn.execute("UPDATE components SET status='active', warehouse_id=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?", (cid,))
    conn.commit()
    conn.close()
# ─── Warehouses ───

def get_all_warehouses():
    conn = get_connection()
    rows = conn.execute("SELECT w.*, COUNT(c.id) as comp_count FROM warehouses w LEFT JOIN components c ON w.id=c.warehouse_id GROUP BY w.id ORDER BY w.name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_warehouse(wid):
    conn = get_connection()
    row = conn.execute("SELECT * FROM warehouses WHERE id=?", (wid,)).fetchone()
    conn.close()
    return dict(row) if row else None

def add_warehouse(name, desc=""):
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO warehouses (name, description) VALUES (?,?)", (name.strip(), desc.strip()))
        wid = cur.lastrowid
        conn.commit()
        conn.close()
        return wid, None
    except Exception as e:
        conn.close()
        return None, str(e)

def delete_warehouse(wid):
    conn = get_connection()
    # 将该仓库下的所有器件放入回收站（软删除）
    conn.execute("UPDATE components SET status='deleted', updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=?", (wid,))
    conn.execute("DELETE FROM warehouses WHERE id=?", (wid,))
    conn.commit()
    conn.close()

def permanent_delete_component(cid):
    conn = get_connection()
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("DELETE FROM components WHERE id=?", (cid,))
    conn.commit()
    conn.close()
