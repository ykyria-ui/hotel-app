import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import os
from sqlalchemy import create_engine # ΝΕΟ: Εργαλείο για σύνδεση με Cloud Databases

st.set_page_config(page_title="Διαχείριση Ξενοδοχείου", layout="wide")

# ==========================================
# --- 🔒 ΣΥΣΤΗΜΑ ΣΥΝΔΕΣΗΣ (LOGIN) ---
# ==========================================
USER_CREDENTIALS = {
    "admin": "123456",
    "reception": "pass2026"
}

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    st.title("🔒 Είσοδος στο Σύστημα")
    col_login1, col_login2, col_login3 = st.columns([1, 2, 1])
    with col_login2:
        with st.form("login_form"):
            username = st.text_input("Όνομα Χρήστη")
            password = st.text_input("Κωδικός Πρόσβασης", type="password")
            submit_login = st.form_submit_button("Είσοδος", type="primary", use_container_width=True)
            if submit_login:
                if username in USER_CREDENTIALS and USER_CREDENTIALS[username] == password:
                    st.session_state["logged_in"] = True
                    st.rerun()
                else:
                    st.error("Λάθος όνομα χρήστη ή κωδικός.")
    st.stop()

with st.sidebar:
    st.write("👤 Συνδεδεμένος Χρήστης")
    if st.button("🚪 Αποσύνδεση", use_container_width=True):
        st.session_state["logged_in"] = False
        st.rerun()

# ==========================================
# --- ☁️ ΣΥΝΔΕΣΗ ΜΕ SUPABASE (POSTGRESQL) ---
# ==========================================
# ΑΝΤΙΚΑΤΕΣΤΗΣΕ ΤΟ ΠΑΡΑΚΑΤΩ LINK ΜΕ ΤΟ ΔΙΚΟ ΣΟΥ ΑΠΟ ΤΟ SUPABASE!
DB_URI = st.secrets["DATABASE_URL"]
# Δημιουργία της "μηχανής" που επικοινωνεί με τη βάση
engine = create_engine(DB_URI)

# Αρχικοποίηση Πίνακα στο Cloud
def init_db():
    try:
        # Δοκιμάζουμε να διαβάσουμε τον πίνακα
        pd.read_sql("SELECT 1 FROM reservations LIMIT 1", engine)
    except Exception:
        # Αν δεν υπάρχει, δημιουργούμε έναν άδειο πίνακα
        df = pd.DataFrame(columns=[
            "Ημερομηνία", "Δωμάτιο", "Τύπος_Δωματίου", "Όνομα", "Επίθετο", "Τηλέφωνο", 
            "Εθνικότητα", "Πηγή", "Ημερήσιο_Έσοδο", "ID_Κράτησης"
        ])
        df.to_sql("reservations", engine, index=False)

init_db()

# ==========================================
# --- Η ΚΥΡΙΑ ΕΦΑΡΜΟΓΗ ---
# ==========================================
ROOMS = {
    "Δίκλινο": ["101", "103", "105", "106", "107", "109", "111", "112", "211", "212"],
    "Τρίκλινο": ["104", "110", "205", "206"],
    "Τετράκλινο": ["102", "108"],
    "Apartment": ["201", "202", "203", "204", "210", "214"],
    "Premium Apartment": ["213"],
    "House": ["209"]
}

ROOM_TO_TYPE = {num: r_type for r_type, numbers in ROOMS.items() for num in numbers}
ALL_ROOM_NUMBERS = sorted(list(ROOM_TO_TYPE.keys()))

SOURCES = ["booking.com", "Expedia", "Airbnb", "Τηλεφωνική", "email"]
NATIONALITIES = ["Ελλάδα", "Ηνωμένο Βασίλειο", "Γερμανία", "Γαλλία", "Ιταλία", "ΗΠΑ", "Άλλο"]

st.title("Σύστημα Διαχείρισης Κρατήσεων Ξενοδοχείου")

tab1, tab2, tab3, tab4 = st.tabs(["📝 Καταχώρηση", "📅 Ημερολόγιο", "📊 Στατιστικά", "⚙️ Διαχείριση"])

# --- ΚΑΡΤΕΛΑ 1: ΚΑΤΑΧΩΡΗΣΗ ---
with tab1:
    st.header("Νέα Κράτηση")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        room_number = st.selectbox("Αριθμός Δωματίου", ALL_ROOM_NUMBERS)
        room_type = ROOM_TO_TYPE[room_number]
        st.info(f"Τύπος: **{room_type}**")
        check_in = st.date_input("Ημερομηνία Άφιξης")
        check_out = st.date_input("Ημερομηνία Αναχώρησης")
        
    with col2:
        first_name = st.text_input("Όνομα")
        last_name = st.text_input("Επίθετο")
        phone = st.text_input("Τηλέφωνο")
        nationality = st.selectbox("Εθνικότητα", NATIONALITIES)
        
    with col3:
        total_amount = st.number_input("Συνολικό Ποσό (€)", min_value=0.0, format="%.2f")
        source = st.selectbox("Πηγή Κράτησης", SOURCES)
        
    if st.button("Αποθήκευση Κράτησης", type="primary"):
        if check_out <= check_in:
            st.error("Η ημερομηνία αναχώρησης πρέπει να είναι μεταγενέστερη της άφιξης.")
        elif total_amount <= 0:
            st.warning("Παρακαλώ εισάγετε ένα έγκυρο ποσό.")
        else:
            days = (check_out - check_in).days
            daily_rate = total_amount / days
            date_list = pd.date_range(start=check_in, periods=days).tolist()
            date_strings = [d.strftime("%Y-%m-%d") for d in date_list]
            
            is_available = True
            # ΝΕΟ: Διαβάζουμε από το Cloud
            df_existing = pd.read_sql("SELECT * FROM reservations", engine)
                
            if not df_existing.empty:
                df_existing['Δωμάτιο'] = df_existing['Δωμάτιο'].astype(str)
                conflicts_all = df_existing[df_existing['Ημερομηνία'].isin(date_strings)]
                conflicts_specific = conflicts_all[conflicts_all['Δωμάτιο'] == room_number]
                
                if not conflicts_specific.empty:
                    is_available = False
                    busy_rooms_of_same_type = conflicts_all[conflicts_all['Τύπος_Δωματίου'] == room_type]['Δωμάτιο'].unique()
                    available_alternatives = [r for r in ROOMS[room_type] if r not in busy_rooms_of_same_type]
                    
                    error_msg = f"❌ Το δωμάτιο {room_number} είναι ήδη κρατημένο."
                    if available_alternatives:
                        error_msg += f"\n\n💡 **Πρόταση:** Ελεύθερα {room_type}:\n **{', '.join(available_alternatives)}**"
                    st.error(error_msg)

            if is_available:
                res_id = datetime.now().strftime("%Y%m%d%H%M%S")
                new_records = []
                for date, d_str in zip(date_list, date_strings):
                    new_records.append({
                        "Ημερομηνία": d_str,
                        "Δωμάτιο": room_number,
                        "Τύπος_Δωματίου": room_type,
                        "Όνομα": first_name,
                        "Επίθετο": last_name,
                        "Τηλέφωνο": phone,
                        "Εθνικότητα": nationality,
                        "Πηγή": source,
                        "Ημερήσιο_Έσοδο": daily_rate,
                        "ID_Κράτησης": res_id
                    })
                
                df_new = pd.DataFrame(new_records)
                # ΝΕΟ: Γράφουμε κατευθείαν στο Cloud (Supabase)
                df_new.to_sql("reservations", engine, if_exists="append", index=False)
                st.success(f"✅ Επιτυχής αποθήκευση στο Cloud! ({days} διανυκτερεύσεις)")

# --- ΚΑΡΤΕΛΑ 2: ΗΜΕΡΟΛΟΓΙΟ GANTT ---
with tab2:
    st.header("Οπτικό Πλάνο Δωματίων")
    try:
        df = pd.read_sql("SELECT * FROM reservations", engine)
        if df.empty:
            st.info("Δεν υπάρχουν ακόμα δεδομένα.")
        else:
            df['Ημερομηνία'] = pd.to_datetime(df['Ημερομηνία'])
            gantt_df = df.groupby(['ID_Κράτησης', 'Δωμάτιο', 'Τύπος_Δωματίου', 'Όνομα', 'Επίθετο', 'Εθνικότητα', 'Πηγή']).agg(
                Έναρξη=('Ημερομηνία', 'min'),
                Λήξη=('Ημερομηνία', 'max')
            ).reset_index()

            gantt_df['Λήξη'] = gantt_df['Λήξη'] + pd.Timedelta(days=1)
            gantt_df['Δωμάτιο'] = gantt_df['Δωμάτιο'].astype(str)
            gantt_df['Ονοματεπώνυμο'] = gantt_df['Όνομα'] + " " + gantt_df['Επίθετο']

            ordered_rooms_by_type = [str(r_num) for r_type in ROOMS.keys() for r_num in sorted(ROOMS[r_type])]

            fig_gantt = px.timeline(
                gantt_df, x_start="Έναρξη", x_end="Λήξη", y="Δωμάτιο", color="Πηγή", 
                hover_name="Ονοματεπώνυμο",
                hover_data={"Τύπος_Δωματίου": True, "Εθνικότητα": True, "Έναρξη": "|%d-%m-%Y", "Λήξη": "|%d-%m-%Y"},
                height=800
            )
            fig_gantt.update_yaxes(type='category', categoryorder='array', categoryarray=ordered_rooms_by_type, autorange="reversed", title_text="Αριθμός Δωματίου", tickmode='linear', showgrid=True)
            fig_gantt.update_xaxes(title_text="Ημερομηνία", showgrid=True, dtick="86400000.0", rangeslider_visible=True)
            fig_gantt.update_layout(bargap=0.4, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_gantt, use_container_width=True)
    except Exception as e:
        st.error(f"Πρόβλημα σύνδεσης: {e}")

# --- ΚΑΡΤΕΛΑ 3: ΣΤΑΤΙΣΤΙΚΑ & ΣΥΓΚΡΙΤΙΚΑ ---
with tab3:
    st.header("Ανάλυση Εσόδων και Συγκριτικά")
    try:
        df = pd.read_sql("SELECT * FROM reservations", engine)
        if not df.empty:
            df['Ημερομηνία'] = pd.to_datetime(df['Ημερομηνία'])
            df['Έτος'] = df['Ημερομηνία'].dt.year
            df['Μήνας'] = df['Ημερομηνία'].dt.month
            df['Εβδομάδα'] = df['Ημερομηνία'].dt.isocalendar().week
            
            available_years = sorted(df['Έτος'].unique(), reverse=True)
            selected_year = st.selectbox("Επιλέξτε Έτος Αναφοράς", available_years)
            df_year = df[df['Έτος'] == selected_year]
            
            weekly_rev = df_year.groupby('Εβδομάδα')['Ημερήσιο_Έσοδο'].sum()
            daily_rev = df_year.groupby('Ημερομηνία')['Ημερήσιο_Έσοδο'].sum()
            
            best_week = weekly_rev.idxmax() if not weekly_rev.empty else "-"
            best_week_val = weekly_rev.max() if not weekly_rev.empty else 0
            best_day = daily_rev.idxmax() if not daily_rev.empty else None
            best_day_str = best_day.strftime("%d/%m/%Y") if best_day else "-"
            best_day_val = daily_rev.max() if not daily_rev.empty else 0
            
            st.markdown("### 🏆 Τα Ρεκόρ του Έτους")
            rec1, rec2 = st.columns(2)
            rec1.success(f"**Πιο Κερδοφόρα Εβδομάδα:** {best_week}η Εβδομάδα ({best_week_val:,.2f} €)")
            rec2.success(f"**Πιο Κερδοφόρα Ημέρα:** {best_day_str} ({best_day_val:,.2f} €)")
            
            st.markdown("---")
            prev_year = selected_year - 1
            df_prev = df[df['Έτος'] == prev_year]
            
            total_revenue = df_year['Ημερήσιο_Έσοδο'].sum()
            total_nights = len(df_year)
            adr = total_revenue / total_nights if total_nights > 0 else 0
            
            prev_revenue = df_prev['Ημερήσιο_Έσοδο'].sum()
            prev_nights = len(df_prev)
            prev_adr = prev_revenue / prev_nights if prev_nights > 0 else 0
            
            kpi1, kpi2, kpi3 = st.columns(3)
            kpi1.metric("Συνολικά Έσοδα", f"{total_revenue:,.2f} €", f"{total_revenue - prev_revenue:,.2f} €" if prev_revenue > 0 else None)
            kpi2.metric("Διανυκτερεύσεις", f"{total_nights}", f"{total_nights - prev_nights}" if prev_nights > 0 else None)
            kpi3.metric("Μέση Τιμή (ADR)", f"{adr:,.2f} €", f"{adr - prev_adr:,.2f} €" if prev_adr > 0 else None)
            
            st.markdown("---")
            st.markdown("### 📊 Αναλύσεις Εσόδων")
            col_chart1, col_chart2, col_chart3 = st.columns(3)
            
            with col_chart1:
                rev_by_room = df_year.groupby('Τύπος_Δωματίου', as_index=False)['Ημερήσιο_Έσοδο'].sum()
                st.plotly_chart(px.bar(rev_by_room, x='Τύπος_Δωματίου', y='Ημερήσιο_Έσοδο', title="Έσοδα ανά Τύπο", text_auto='.2f', color='Τύπος_Δωματίου'), use_container_width=True)
                
            with col_chart2:
                rev_by_nat = df_year.groupby('Εθνικότητα', as_index=False)['Ημερήσιο_Έσοδο'].sum()
                fig_nat = px.pie(rev_by_nat, names='Εθνικότητα', values='Ημερήσιο_Έσοδο', title="Έσοδα ανά Εθνικότητα", hole=0.3)
                fig_nat.update_traces(textposition='inside', textinfo='percent+label')
                st.plotly_chart(fig_nat, use_container_width=True)
                
            with col_chart3:
                rev_by_source = df_year.groupby('Πηγή', as_index=False)['Ημερήσιο_Έσοδο'].sum()
                fig_source = px.pie(rev_by_source, names='Πηγή', values='Ημερήσιο_Έσοδο', title="Έσοδα ανά Πηγή")
                fig_source.update_traces(textposition='inside', textinfo='percent+label')
                st.plotly_chart(fig_source, use_container_width=True)

            st.markdown("---")
            st.markdown("### 📈 Συγκριτικά (Year-over-Year)")
            df_yoy = df[df['Έτος'].isin([selected_year, prev_year])]
            
            col_yoy1, col_yoy2 = st.columns(2)
            with col_yoy1:
                monthly_yoy = df_yoy.groupby(['Έτος', 'Μήνας'], as_index=False)['Ημερήσιο_Έσοδο'].sum()
                monthly_yoy['Έτος'] = monthly_yoy['Έτος'].astype(str)
                st.plotly_chart(px.bar(monthly_yoy, x='Μήνας', y='Ημερήσιο_Έσοδο', color='Έτος', barmode='group'), use_container_width=True)

            with col_yoy2:
                weekly_yoy = df_yoy.groupby(['Έτος', 'Εβδομάδα'], as_index=False)['Ημερήσιο_Έσοδο'].sum()
                weekly_yoy['Έτος'] = weekly_yoy['Έτος'].astype(str)
                st.plotly_chart(px.line(weekly_yoy, x='Εβδομάδα', y='Ημερήσιο_Έσοδο', color='Έτος', markers=True), use_container_width=True)
        else:
            st.info("Δεν υπάρχουν δεδομένα.")
    except Exception as e:
        st.error(f"Πρόβλημα σύνδεσης: {e}")

# --- ΚΑΡΤΕΛΑ 4: ΔΙΑΧΕΙΡΙΣΗ ΔΕΔΟΜΕΝΩΝ ---
with tab4:
    st.header("Επεξεργασία και Εξαγωγή Δεδομένων")
    try:
        df = pd.read_sql("SELECT * FROM reservations", engine)
        if not df.empty:
            edited_df = st.data_editor(df, num_rows="dynamic", use_container_width=True)
            if st.button("💾 Αποθήκευση Αλλαγών", type="primary"):
                # Διαγράφουμε τα παλιά και τα αντικαθιστούμε με τα επεξεργασμένα στο Cloud
                edited_df.to_sql("reservations", engine, if_exists="replace", index=False)
                st.success("Οι αλλαγές αποθηκεύτηκαν στο Cloud!")
                st.rerun()
            
            st.markdown("---")
            csv = edited_df.to_csv(index=False).encode('utf-8')
            st.download_button(label="📥 Κατέβασμα σε CSV (για Excel)", data=csv, file_name='reservations_export.csv', mime='text/csv')
        else:
            st.info("Δεν υπάρχουν δεδομένα.")
    except Exception as e:
        st.error(f"Πρόβλημα σύνδεσης: {e}")