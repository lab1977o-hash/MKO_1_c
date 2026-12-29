import os
import sys
import hashlib
import threading
import csv
import sqlite3
from datetime import datetime
import flet as ft

APP_DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.dirname(os.path.abspath(__file__))
os.makedirs(APP_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DIR, "mko_1.db")

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def get_db():
    return sqlite3.connect(DB_PATH)

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY,
                date TEXT,
                name TEXT,
                description TEXT,
                amount REAL,
                currency TEXT,
                type TEXT
            )
        """)
        try:
            conn.execute("ALTER TABLE records ADD COLUMN type TEXT DEFAULT 'مقبوض'")
        except sqlite3.OperationalError:
            pass

        conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('password', ?)", (hash_password("0000"),))

def verify_password(input_pass: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key='password'").fetchone()
    if not row:
        return input_pass == "0000"
    saved = row[0]
    if saved == hash_password(input_pass) or saved == input_pass:
        if saved == input_pass:
            set_saved_password(input_pass)
        return True
    return False

def set_saved_password(new_pass: str):
    with get_db() as conn:
        conn.execute("UPDATE settings SET value=? WHERE key='password'", (hash_password(new_pass),))

def get_next_id() -> str:
    with get_db() as conn:
        rows = conn.execute("SELECT id FROM records").fetchall()
    max_id = 0
    for (r_id,) in rows:
        try:
            num = int(str(r_id).strip())
            if num > max_id:
                max_id = num
        except ValueError:
            continue
    return str(max_id + 1)

def parse_amount(val) -> float:
    if val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    arabic_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩،", "0123456789.")
    cleaned = str(val).translate(arabic_digits).replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return 0.0

def fmt_num(num: float) -> str:
    return f"{num:,.2f}" if num % 1 != 0 else f"{int(num):,}"

def normalize_date(d_str):
    if not d_str:
        return None
    arabic_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    s = str(d_str).translate(arabic_digits).strip().replace("-", "/")
    for fmt in ("%d/%m/%Y", "%d/%m/%Y", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

def main(page: ft.Page):
    init_db()
    page.title = "MKO"
    page.bgcolor = "#1A1A19"
    page.rtl = True
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 15

    def show_main_app():
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START
        page.horizontal_alignment = ft.CrossAxisAlignment.START

        def show_msg(text, color="green"):
            snack = ft.SnackBar(content=ft.Text(text, weight=ft.FontWeight.BOLD), bgcolor=color)
            page.overlay.append(snack)
            snack.open = True
            page.update()

        def create_input(label_text, width=160, height=None, keyboard_type=ft.KeyboardType.TEXT, hint_text=None, value=None, on_change=None):
            return ft.TextField(
                label=label_text,
                hint_text=hint_text,
                value=value,
                width=width,
                height=height,
                dense=True,
                text_size=12,
                content_padding=ft.Padding.symmetric(horizontal=8, vertical=8),
                filled=True,
                fill_color="#C7C7A1",
                bgcolor="#C7C7A1",
                color="#1A1A19",
                label_style=ft.TextStyle(color="#1A1A19", weight=ft.FontWeight.BOLD, size=12),
                border=ft.OutlineInputBorder(
                    border_radius=8,
                    side=ft.BorderSide(1, "#C7C7A1"),
                ),
                text_align=ft.TextAlign.RIGHT,
                keyboard_type=keyboard_type,
                on_change=on_change,
            )

        def get_today_str():
            return datetime.now().strftime("%d/%m/%Y")

        today_str = get_today_str()

        idt = create_input("الرقم", width=50, keyboard_type=ft.KeyboardType.NUMBER, value=get_next_id())
        datet = create_input("التاريخ", width=110, value=today_str, hint_text=today_str, on_change=lambda e: update_totals())
        namet = create_input("الاسم", width=160)
        dest = create_input("الوصف", width=200)
        monyt = create_input("المبلغ", width=100, keyboard_type=ft.KeyboardType.NUMBER)

        curt = ft.Dropdown(
            label="العملة",
            width=90,
            dense=True,
	    height=35,
            text_size=13,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            filled=True,
            fill_color="#AAA1C7",
            bgcolor="#C7C7A1",
            color="#1A1A19",
            label_style=ft.TextStyle(color="#1A1A19", weight=ft.FontWeight.BOLD, size=12),
            border=ft.OutlineInputBorder(
                border_radius=8,
                side=ft.BorderSide(1, "#AAA1C7"),
            ),
            value="select",
            options=[
                ft.dropdown.Option("select", "اختر العملة"),
                ft.dropdown.Option("ليرة", "ليرة"),
                ft.dropdown.Option("دولار", "دولار"),
            ],
        )

        typet = ft.Dropdown(
            label="النوع",
            width=150,
            dense=True,
            text_size=13,
            height=35,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            filled=True,
            fill_color="#C7C7A1",
            bgcolor="#C7C7A1",
            color="#1A1A19",
            label_style=ft.TextStyle(color="#1A1A19", weight=ft.FontWeight.BOLD, size=12),
            border=ft.OutlineInputBorder(
                border_radius=8,
                side=ft.BorderSide(1, "#C7C7A1"),
            ),
            value="select",
            options=[
                ft.dropdown.Option("select", "اختر النوع"),
                ft.dropdown.Option("مقبوض", "مقبوض"),
                ft.dropdown.Option("مدفوع", "مدفوع"),
            ],
        )

        active_date_lbl = ft.Text(f"التاريخ المعتمد: {today_str} (اليوم)", size=13, weight=ft.FontWeight.BOLD, color="#C7C7A1")

        b_in_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        b_in_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        b_out_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        b_out_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        before_syp_txt = ft.Text("0", size=14, weight=ft.FontWeight.BOLD, color="#FBBF24")
        before_usd_txt = ft.Text("0", size=14, weight=ft.FontWeight.BOLD, color="#FBBF24")

        e_in_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        e_in_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        e_out_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        e_out_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        exact_syp_txt = ft.Text("0", size=14, weight=ft.FontWeight.BOLD, color="#38BDF8")
        exact_usd_txt = ft.Text("0", size=14, weight=ft.FontWeight.BOLD, color="#38BDF8")

        tot_in_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        tot_in_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#34D399")
        tot_out_syp_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        tot_out_usd_txt = ft.Text("0", size=13, weight=ft.FontWeight.BOLD, color="#F87171")
        total_syp_txt = ft.Text("0", size=15, weight=ft.FontWeight.BOLD, color="#4ADE80")
        total_usd_txt = ft.Text("0", size=15, weight=ft.FontWeight.BOLD, color="#4ADE80")

        def update_totals():
            with get_db() as conn:
                all_rows = conn.execute("SELECT date, amount, currency, type FROM records").fetchall()

            raw_target = datet.value.strip() if datet.value else ""
            current_today = datetime.now().date()

            if not raw_target:
                target_date = current_today
                active_date_lbl.value = f"التاريخ المعتمد: {target_date} (اليوم)"
            else:
                target_date = normalize_date(raw_target)
                suffix = " (اليوم)" if target_date == current_today else ""
                active_date_lbl.value = f"التاريخ المعتمد: {target_date or raw_target}{suffix}"

            b_in_syp = b_in_usd = b_out_syp = b_out_usd = 0.0
            e_in_syp = e_in_usd = e_out_syp = e_out_usd = 0.0

            for r_date, r_amt, r_curr, r_type in all_rows:
                val = parse_amount(r_amt)
                is_paid = str(r_type).strip() == "مدفوع"
                curr = str(r_curr).strip()
                is_syp = "ليرة" in curr
                is_usd = "دولار" in curr

                row_d = normalize_date(r_date)
                if target_date and row_d:
                    if row_d < target_date:
                        if is_paid:
                            if is_syp: b_out_syp += val
                            elif is_usd: b_out_usd += val
                        else:
                            if is_syp: b_in_syp += val
                            elif is_usd: b_in_usd += val
                    elif row_d == target_date:
                        if is_paid:
                            if is_syp: e_out_syp += val
                            elif is_usd: e_out_usd += val
                        else:
                            if is_syp: e_in_syp += val
                            elif is_usd: e_in_usd += val
                elif raw_target and raw_target in str(r_date):
                    if is_paid:
                        if is_syp: e_out_syp += val
                        elif is_usd: e_out_usd += val
                    else:
                        if is_syp: e_in_syp += val
                        elif is_usd: e_in_usd += val

            b_net_syp = b_in_syp - b_out_syp
            b_net_usd = b_in_usd - b_out_usd
            e_net_syp = e_in_syp - e_out_syp
            e_net_usd = e_in_usd - e_out_usd

            tot_in_syp = b_in_syp + e_in_syp
            tot_in_usd = b_in_usd + e_in_usd
            tot_out_syp = b_out_syp + e_out_syp
            tot_out_usd = b_out_usd + e_out_usd
            tot_net_syp = b_net_syp + e_net_syp
            tot_net_usd = b_net_usd + e_net_usd

            b_in_syp_txt.value, b_in_usd_txt.value = fmt_num(b_in_syp), fmt_num(b_in_usd)
            b_out_syp_txt.value, b_out_usd_txt.value = fmt_num(b_out_syp), fmt_num(b_out_usd)
            before_syp_txt.value, before_usd_txt.value = fmt_num(b_net_syp), fmt_num(b_net_usd)

            e_in_syp_txt.value, e_in_usd_txt.value = fmt_num(e_in_syp), fmt_num(e_in_usd)
            e_out_syp_txt.value, e_out_usd_txt.value = fmt_num(e_out_syp), fmt_num(e_out_usd)
            exact_syp_txt.value, exact_usd_txt.value = fmt_num(e_net_syp), fmt_num(e_net_usd)

            tot_in_syp_txt.value, tot_in_usd_txt.value = fmt_num(tot_in_syp), fmt_num(tot_in_usd)
            tot_out_syp_txt.value, tot_out_usd_txt.value = fmt_num(tot_out_syp), fmt_num(tot_out_usd)
            total_syp_txt.value, total_usd_txt.value = fmt_num(tot_net_syp), fmt_num(tot_net_usd)

            page.update()

        data_table = ft.DataTable(
            bgcolor="#262624",
            border=ft.Border.all(1, "#3F3F3C"),
            border_radius=10,
            heading_row_color="#333330",
            columns=[
                ft.DataColumn(ft.Text("الرقم", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("التاريخ", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("الاسم", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("الوصف", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("المبلغ", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("العملة", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
                ft.DataColumn(ft.Text("النوع", color="#C7C7A1", weight=ft.FontWeight.BOLD)),
            ],
            rows=[],
        )

        search_box = create_input("بحث بالرقم أو الاسم أو الوصف أو التاريخ...", width=150, on_change=lambda e: load_data())
        filter_type = ft.Dropdown(
            label="تصفية حسب النوع",
            width=150,
            dense=True,
            text_size=13,
            content_padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            filled=True,
            fill_color="#C7C7A1",
            bgcolor="#C7C7A1",
            color="#1A1A19",
            height=35,
            label_style=ft.TextStyle(color="#1A1A19", weight=ft.FontWeight.BOLD, size=12),
            border=ft.OutlineInputBorder(
                border_radius=8,
                side=ft.BorderSide(1, "#C7C7A1"),
            ),
            value="all",
            on_select=lambda e: load_data(),
            options=[
                ft.dropdown.Option("all", "الكل"),
                ft.dropdown.Option("مقبوض", "مقبوض فقط"),
                ft.dropdown.Option("مدفوع", "مدفوع فقط"),
            ],
        )

        def get_filtered_rows():
            query = search_box.value.strip() if search_box.value else ""
            selected_filter = filter_type.value if (filter_type.value and filter_type.value != "all") else None

            sql = "SELECT id, date, name, description, amount, currency, type FROM records WHERE 1=1"
            params = []

            if query:
                q = f"%{query}%"
                sql += " AND (id LIKE ? OR date LIKE ? OR name LIKE ? OR description LIKE ?)"
                params.extend([q, q, q, q])

            if selected_filter:
                sql += " AND type = ?"
                params.append(selected_filter)

            sql += " ORDER BY rowid DESC"

            with get_db() as conn:
                return conn.execute(sql, params).fetchall()

        def load_data(e=None):
            rows = get_filtered_rows()
            data_table.rows.clear()
            for r in rows:
                r_type = str(r[6]).strip() if r[6] else "مقبوض"
                type_color = "#F87171" if r_type == "مدفوع" else "#34D399"
                data_table.rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(str(r[0]), color="white")),
                            ft.DataCell(ft.Text(str(r[1]), color="white")),
                            ft.DataCell(ft.Text(str(r[2]), color="white")),
                            ft.DataCell(ft.Text(str(r[3]), color="white")),
                            ft.DataCell(ft.Text(fmt_num(parse_amount(r[4])), color="white", weight=ft.FontWeight.BOLD)),
                            ft.DataCell(ft.Text(str(r[5]), color="white")),
                            ft.DataCell(ft.Text(r_type, color=type_color, weight=ft.FontWeight.BOLD)),
                        ],
                        on_select_change=lambda e, row=r: select_row(row),
                    )
                )
            update_totals()

        def clear_fields(e=None):
            idt.value = get_next_id()
            datet.value = get_today_str()
            namet.value, dest.value, monyt.value = "", "", ""
##            curt.value = "ليرة"
##            typet.value = "مقبوض"
            search_box.value = ""
            filter_type.value = "all"
            load_data()
            page.update()

        def select_row(r):
            idt.value = str(r[0])
            datet.value = str(r[1])
            namet.value = str(r[2])
            dest.value = str(r[3])
            amt_val = parse_amount(r[4])
            monyt.value = str(int(amt_val)) if amt_val % 1 == 0 else str(amt_val)
            curt.value = str(r[5]).strip()
            typet.value = str(r[6]).strip() if r[6] else "select"
            update_totals()
            show_msg(f"تم تحديد السجل رقم: {r[0]}", "#3B82F6")

        def save_data(e):
            if not idt.value or not namet.value:
                show_msg("يرجى إدخال الرقم والاسم على الأقل!", "red")
                return
            if curt.value == "" or not curt.value:
                show_msg("يرجى اختيار العملة!", "orange")
                return
            if typet.value == "select" or not typet.value:
                show_msg("يرجى اختيار النوع (مقبوض أو مدفوع)!", "orange")
                return

            rec_date = (datet.value or "").strip() or get_today_str()
            amt_num = parse_amount(monyt.value)

            try:
                with get_db() as conn:
                    conn.execute(
                        "INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (
                            (idt.value or "").strip(),
                            rec_date,
                            (namet.value or "").strip(),
                            (dest.value or "").strip(),
                            amt_num,
                            (curt.value or "").strip(),
                            (typet.value or "").strip(),
                        )
                    )
                    conn.commit()
                show_msg("تم حفظ السجل بنجاح", "green")
                clear_fields()
                load_data()
            except sqlite3.IntegrityError:
                show_msg("رقم السجل موجود مسبقاً!", "red")
            except Exception as ex:
                show_msg(f"حدث خطأ: {ex}", "red")

        def update_data(e):
            if not idt.value:
                show_msg("يرجى إدخال أو تحديد رقم السجل للتعديل!", "red")
                return
            if curt.value == "ليرة" or typet.value == "select":
                show_msg("يرجى اختيار العملة والنوع!", "orange")
                return

            rec_date = (datet.value or "").strip() or get_today_str()
            amt_num = parse_amount(monyt.value)

            with get_db() as conn:
                cur = conn.execute(
                    "UPDATE records SET date=?, name=?, description=?, amount=?, currency=?, type=? WHERE id=?",
                    (
                        rec_date,
                        (namet.value or "").strip(),
                        (dest.value or "").strip(),
                        amt_num,
##                        (curt.value or "").strip(),
##                        (typet.value or "").strip(),
                        (idt.value or "").strip(),
                    )
                )
                conn.commit()
                updated = cur.rowcount

            if updated > 0:
                show_msg("تم تعديل السجل بنجاح", "#3B82F6")
                clear_fields()
                load_data()
            else:
                show_msg("لم يتم العثور على سجل بهذا الرقم!", "red")

        delete_confirm_txt = ft.Text("", color="#E5E7EB", size=14)

        def close_delete_dialog(e=None):
            delete_dialog.open = False
            page.update()

        def confirm_delete_action(e):
            close_delete_dialog()
            with get_db() as conn:
                cur = conn.execute("DELETE FROM records WHERE id=?", (idt.value.strip(),))
                deleted = cur.rowcount

            if deleted > 0:
                show_msg("تم حذف السجل بنجاح", "#EF4444")
                clear_fields()
            else:
                show_msg("لم يتم العثور على سجل بهذا الرقم!", "red")

        delete_dialog = ft.AlertDialog(
            modal=True,
            bgcolor="#262624",
            title=ft.Text("تأكيد الحذف", color="#F87171", weight=ft.FontWeight.BOLD),
            content=delete_confirm_txt,
            actions=[
                ft.Button("نعم، احذف", on_click=confirm_delete_action, bgcolor="#DC2626", color="white"),
                ft.Button("إلغاء", on_click=close_delete_dialog, bgcolor="#6B7280", color="white"),
            ],
        )

        def delete_data(e):
            if not idt.value:
                show_msg("يرجى إدخال أو تحديد رقم السجل للحذف!", "red")
                return
            delete_confirm_txt.value = f"هل أنت متأكد من حذف السجل رقم ({idt.value.strip()})؟ لا يمكن التراجع عن هذه العملية."
            if delete_dialog not in page.overlay:
                page.overlay.append(delete_dialog)
            delete_dialog.open = True
            page.update()

        def export_csv(e):
            rows = get_filtered_rows()
            if not rows:
                show_msg("لا توجد سجلات لتصديرها!", "orange")
                return

            csv_path = os.path.join(APP_DIR, f"export_{datetime.now().strftime('%d%m%y_%H%M%S')}.csv")
            tot_syp = 0.0
            tot_usd = 0.0

            with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["الرقم", "التاريخ", "الاسم", "الوصف", "المبلغ", "العملة", "النوع"])
                for r in rows:
                    amt = parse_amount(r[4])
                    sign = -1 if str(r[6]).strip() == "مدفوع" else 1
                    if "ليرة" in str(r[5]):
                        tot_syp += amt * sign
                    elif "دولار" in str(r[5]):
                        tot_usd += amt * sign
                    writer.writerow([r[0], r[1], r[2], r[3], amt, r[5], r[6]])

                writer.writerow([])
                writer.writerow(["", "", "", "الصافي (ليرة):", tot_syp, "ليرة", ""])
                writer.writerow(["", "", "", "الصافي (دولار):", tot_usd, "دولار", ""])

            show_msg(f"تم تصدير ({len(rows)}) سجل إلى: {csv_path}", "#10B981")

        # ==========================================
        # نافذة تغيير كلمة السر
        # ==========================================
        old_pass_f = create_input("كلمة السر الحالية", width=260)
        old_pass_f.password = True
        old_pass_f.can_reveal_password = True

        new_pass_f = create_input("كلمة السر الجديدة", width=260)
        new_pass_f.password = True
        new_pass_f.can_reveal_password = True

        confirm_pass_f = create_input("تأكيد كلمة السر الجديدة", width=260)
        confirm_pass_f.password = True
        confirm_pass_f.can_reveal_password = True

        pass_dialog_msg = ft.Text("", color="#F87171", size=13, weight=ft.FontWeight.BOLD)

        def close_pass_dialog(e=None):
            pass_dialog.open = False
            page.update()

        def save_new_password(e):
            if not verify_password(old_pass_f.value or ""):
                pass_dialog_msg.value = "كلمة السر الحالية غير صحيحة!"
                page.update()
                return
            if not new_pass_f.value or len(new_pass_f.value.strip()) < 3:
                pass_dialog_msg.value = "يرجى إدخال كلمة سر جديدة (3 أحرف على الأقل)!"
                page.update()
                return
            if new_pass_f.value != confirm_pass_f.value:
                pass_dialog_msg.value = "كلمتا السر الجديدتان غير متطابقتين!"
                page.update()
                return

            set_saved_password(new_pass_f.value.strip())
            close_pass_dialog()
            show_msg("تم تغيير كلمة السر وتشفيرها بنجاح!", "#10B981")

        pass_dialog = ft.AlertDialog(
            modal=True,
            bgcolor="#262624",
            title=ft.Text("تغيير كلمة السر", color="#C7C7A1", weight=ft.FontWeight.BOLD),
            content=ft.Column([
                old_pass_f,
                new_pass_f,
                confirm_pass_f,
                pass_dialog_msg,
            ], tight=True, spacing=10),
            actions=[
                ft.Button("حفظ", on_click=save_new_password, bgcolor="#16A34A", color="white"),
                ft.Button("إلغاء", on_click=close_pass_dialog, bgcolor="#6B7280", color="white"),
            ],
        )

        def open_pass_dialog(e):
            old_pass_f.value = ""
            new_pass_f.value = ""
            confirm_pass_f.value = ""
            pass_dialog_msg.value = ""
            if pass_dialog not in page.overlay:
                page.overlay.append(pass_dialog)
            pass_dialog.open = True
            page.update()

        # ==========================================
        # دالة إنهاء وإغلاق البرنامج
        # ==========================================
        def exit_app(e):
            page.clean()
            page.vertical_alignment = ft.MainAxisAlignment.CENTER
            page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
            page.add(
                ft.Column([
                    ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, size=60, color="#4ADE80"),
                    ft.Text("تم إنهاء البرنامج وإيقاف الخادم بنجاح.", size=22, weight=ft.FontWeight.BOLD, color="#C7C7A1"),
                    ft.Text("يمكنك إغلاق نافذة المتصفح الآن.", size=15, color="#9CA3AF"),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10)
            )
            page.update()
            threading.Timer(1.2, lambda: sys.exit(0)).start()

        def stat_line(title, syp_ctrl, usd_ctrl, title_color="#E5E7EB"):
            return ft.Row([
                ft.Text(title, color=title_color, weight=ft.FontWeight.BOLD, size=13),
                ft.Text("ل.س:", color="#9CA3AF", size=12), syp_ctrl,
                ft.Text(" | $:", color="#9CA3AF", size=12), usd_ctrl,
            ], spacing=4)

        def summary_card(title, title_color, rows_list):
            return ft.Container(
                width=250,
                bgcolor="#262624",
                padding=10,
                border_radius=10,
                border=ft.Border.all(1, "#3F3F3C"),
                content=ft.Column([
                    ft.Text(title, color=title_color, weight=ft.FontWeight.BOLD, size=12),
                    ft.Divider(height=4, color="#3F3F3C"),
                    *rows_list
                ], spacing=4)
            )

        summary_panel = ft.Column([
            active_date_lbl,
            ft.Row([
                summary_card("أولاً: حركة التاريخ المحدد", "#38BDF8", [
                    stat_line("مقبوض اليوم:", e_in_syp_txt, e_in_usd_txt, "#34D399"),
                    stat_line("مدفوع اليوم:", e_out_syp_txt, e_out_usd_txt, "#F87171"),
                    stat_line("صافي اليوم:", exact_syp_txt, exact_usd_txt, "#38BDF8"),
                ]),
                summary_card("ثانياً: ما قبل التاريخ المحدد", "#FBBF24", [
                    stat_line("سابق:", b_in_syp_txt, b_in_usd_txt, "#34D399"),
                    stat_line("سابق:", b_out_syp_txt, b_out_usd_txt, "#F87171"),
                    stat_line("سابق:", before_syp_txt, before_usd_txt, "#FBBF24"),
                ]),
                summary_card("ثالثاً: الإجمالي الكلي", "#4ADE80", [
                    stat_line("إجمالي:", tot_in_syp_txt, tot_in_usd_txt, "#34D399"),
                    stat_line("إجمالي:", tot_out_syp_txt, tot_out_usd_txt, "#F87171"),
                    stat_line("الإجمالي:", total_syp_txt, total_usd_txt, "#4ADE80"),
                ]),
            ], scroll=ft.ScrollMode.AUTO, spacing=6)
        ], spacing=6)

        table_section = ft.Column([
            ft.Row([search_box, filter_type], wrap=True, spacing=10),
            summary_panel,
            ft.Container(
                height=380,
                border=ft.Border.all(1, "#3F3F3C"),
                border_radius=10,
                padding=5,
                content=ft.Column([
                    ft.Row([data_table], scroll=ft.ScrollMode.AUTO)
                ], scroll=ft.ScrollMode.AUTO)
            )
        ], spacing=10)

        page.add(
            ft.Row([
                ft.Text("نظام إدارة الحسابات - MKO", size=15, weight=ft.FontWeight.BOLD, color="#C7C7A1"),
                ft.Button("إنهاء البرنامج", width=120, on_click=exit_app, bgcolor="#991B1B", color="white"),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            ft.Row([idt, datet, namet, dest, monyt, curt, typet], wrap=True, spacing=5),
            ft.Row([
                ft.Button("حفظ", width=75, on_click=save_data, bgcolor="#16A34A", color="white"),
                ft.Button("تعديل", width=82, on_click=update_data, bgcolor="#2563EB", color="white"),
                ft.Button("حذف", width=82, on_click=delete_data, bgcolor="#DC2626", color="white"),
                ft.Button("تصدير CSV", width=115, on_click=export_csv, bgcolor="#0D9488", color="white"),
                ft.Button("تغيير كلمة السر", width=140, on_click=open_pass_dialog, bgcolor="#D97706", color="white"),
                ft.Button("تفريغ / سجل جديد", width=150, on_click=clear_fields, bgcolor="#6B7280", color="white"),
            ], wrap=True, spacing=3),
            ft.Divider(height=5, color="#3F3F3C"),
            table_section,
        )

        load_data()

    # ==========================================
    # شاشة قفل البرنامج بكلمة السر
    # ==========================================
    pass_input = ft.TextField(
        label="أدخل كلمة السر",
        password=True,
        can_reveal_password=True,
        width=280,
        filled=True,
        fill_color="#C7C7A1",
        bgcolor="#C7C7A1",
        color="#1A1A19",
        label_style=ft.TextStyle(color="#1A1A19", weight=ft.FontWeight.BOLD),
        border=ft.OutlineInputBorder(
            border_radius=8,
            side=ft.BorderSide(1, "#C7C7A1"),
        ),
        text_align=ft.TextAlign.CENTER,
        autofocus=True,
        on_submit=lambda e: check_password(e),
    )

    error_lbl = ft.Text("", color="#F87171", size=14, weight=ft.FontWeight.BOLD)

    def check_password(e):
        if verify_password(pass_input.value or ""):
            show_main_app()
        else:
            error_lbl.value = "كلمة السر غير صحيحة! حاول مرة أخرى."
            pass_input.value = ""
            pass_input.focus()
            page.update()

    login_box = ft.Container(
        width=340,
        bgcolor="#262624",
        padding=25,
        border_radius=12,
        border=ft.Border.all(1, "#3F3F3C"),
        content=ft.Column([
            ft.Icon(ft.Icons.LOCK_OUTLINE, size=48, color="#C7C7A1"),
            ft.Text("نظام إدارة الحسابات - MKO", size=18, weight=ft.FontWeight.BOLD, color="#C7C7A1"),
            ft.Text("البرنامج محمي بكلمة مرور", size=13, color="#9CA3AF"),
            ft.Divider(height=10, color="transparent"),
            pass_input,
            error_lbl,
            ft.Button(
                "دخول",
                width=280,
                height=35,
                bgcolor="#16A34A",
                color="white",
                on_click=check_password
            ),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12)
    )

    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.add(login_box)

if __name__ == "__main__":
    ft.run(main)

    ##    ft.run(main, view=ft.AppView.WEB_BROWSER)
