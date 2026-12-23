import copy, io, json, shutil
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
import fdss_engine as fe

st.set_page_config(page_title="SPK KIP Kuliah - Univ. Lembah Dempo", page_icon="🎓", layout="wide")
DIR = Path(__file__).parent
DB, RULES, BACKUP = str(DIR/"data_kip.db"), DIR/"rules_config.json", DIR/"05_SISTEM_UPDATE_AMAN"
cfg = json.loads(RULES.read_text(encoding="utf-8"))

fe.init_db(DB)
if fe.baca("calon_pendaftar", DB).empty:
    excel = DIR/"Data_Pendaftar_KIP_Unived.xlsx"
    awal = pd.read_excel(excel, dtype={"NIK":str}) if excel.exists() else fe.buat_data()
    fe.simpan_pendaftar(awal, DB)
    if not excel.exists():  # data simulasi: 25 teratas berstatus terverifikasi, sama seperti baseline
        for no in fe.evaluasi(awal, cfg).head(25).No_Pendaftaran:
            c = fe.koneksi(DB); c.execute("UPDATE calon_pendaftar SET status_verifikasi='Terverifikasi' WHERE No_Pendaftaran=?",(no,)); c.commit(); c.close()
# evaluasi ulang otomatis bila aturan atau data berubah
c = fe.koneksi(DB)
h = fe.hash_aturan(cfg)
lama = c.execute("SELECT nilai FROM meta WHERE kunci='hash_aturan'").fetchone()
kurang = c.execute("SELECT COUNT(*) FROM calon_pendaftar").fetchone()[0] != c.execute("SELECT COUNT(*) FROM hasil_evaluasi_fdss").fetchone()[0]
c.close()
if kurang or not lama or lama[0] != h: fe.evaluasi_massal(cfg, DB)

def data():
    return fe.evaluasi(fe.baca("calon_pendaftar", DB), cfg)

def tulis(sql, args, aksi, aktor):
    c = fe.koneksi(DB); c.execute(sql, args); fe.catat(c, aktor, aksi); c.commit(); c.close()

def login(role):
    if st.session_state.get("role") == role:
        if st.sidebar.button("Keluar"): st.session_state.pop("role"); st.rerun()
        return True
    with st.form(f"login_{role}"):
        u, p = st.text_input("Username"), st.text_input("Password", type="password")
        if st.form_submit_button("Masuk"):
            users = fe.baca("users", DB)
            if ((users.username==u) & (users.password_hash==fe.hash_pwd(p)) & (users.role==role)).any():
                st.session_state.role = role; st.rerun()
            st.error("Username atau password salah.")
    return False

st.sidebar.title("🎓 KIP Kuliah FDSS")
menu = st.sidebar.radio("Portal", ["Publik & Transparansi","Calon Pendaftar","Operator Kemahasiswaan","Administrator Utama"])
st.title(menu)
KOL = ["Peringkat","No_Pendaftaran","Nama Siswa","Pilihan Prodi 1","Skor_Pakar","Indeks_Fuzzy","Kategori_FDSS","Status_Peringkat"]

if menu.startswith("Publik"):
    d = data()
    a,b,c_,e = st.columns(4)
    a.metric("Pendaftar", len(d)); b.metric("Lolos administrasi", int((~d.Flag_Gugur).sum()))
    c_.metric("Sangat Layak", int((d.Kategori_FDSS=="SANGAT LAYAK").sum())); e.metric("Gugur administratif", int(d.Flag_Gugur.sum()))
    st.subheader("Distribusi keputusan FDSS"); st.bar_chart(d.Kategori_FDSS.value_counts())
    st.subheader("Cek status")
    no = st.text_input("Nomor pendaftaran (contoh: KIP2026-0001)").strip().upper()
    if no:
        r = d[d.No_Pendaftaran.str.upper()==no]
        if r.empty: st.warning("Nomor pendaftaran tidak ditemukan.")
        else:
            r = r.iloc[0]; nik = str(r.NIK)
            st.info(f"**{r['Nama Siswa']}** · NIK {nik[:4]}{'*'*max(len(nik)-8,0)}{nik[-4:] if len(nik)>8 else ''}\n\n"
                    f"Kategori: **{r.Kategori_FDSS}** · Indeks {r.Indeks_Fuzzy:.4f} · Peringkat {'-' if r.Flag_Gugur else r.Peringkat}")
            sk = fe.baca("penetapan_final", DB); s = sk[sk.no_pendaftaran==r.No_Pendaftaran]
            if s.empty: st.caption("Belum ada SK penetapan. Hasil di atas adalah rekomendasi sistem.")
            else: st.success(f"Ditetapkan sebagai penerima (SK {s.iloc[0].nomor_sk}).")

elif menu == "Calon Pendaftar":
    mode = st.radio("Jenis pengisian", ["Pendaftaran baru","Perbarui profil"], horizontal=True)
    semua, lama_ = fe.baca("calon_pendaftar", DB), None
    if mode == "Perbarui profil":
        no = st.text_input("Nomor pendaftaran").strip().upper(); nik = st.text_input("NIK (verifikasi pemilik)", type="password").strip()
        r = semua[(semua.No_Pendaftaran==no) & (semua.NIK==nik)]
        if r.empty: st.info("Masukkan nomor pendaftaran dan NIK yang cocok."); st.stop()
        lama_ = r.iloc[0]
    with st.form("daftar"):
        nilai = {}
        nama = st.text_input("Nama lengkap", "" if lama_ is None else lama_["Nama Siswa"])
        nik_baru = lama_["NIK"] if lama_ is not None else st.text_input("NIK (16 digit)", max_chars=16)
        cols = st.columns(2)
        for i,(k,opsi) in enumerate(fe.VOCAB.items()):
            if k in ("No. KIP","No. KKS"):
                nilai[k] = cols[i%2].text_input(f"{k} (isi - jika tidak punya)", "-" if lama_ is None else lama_[k])
            else:
                if lama_ is not None and lama_[k] not in opsi: opsi = [lama_[k]] + opsi
                nilai[k] = cols[i%2].selectbox(k, opsi, index=0 if lama_ is None else opsi.index(lama_[k]))
        km = 10 if lama_ is None or pd.isna(lama_[fe.JARAK]) else int(min(max(lama_[fe.JARAK],1),60))
        nilai[fe.JARAK] = st.number_input(fe.JARAK, 1, 60, km)
        if st.form_submit_button("Simpan & hitung"):
            if not nama.strip() or not (str(nik_baru).isdigit() and len(str(nik_baru))==16):
                st.error("Nama wajib diisi dan NIK harus 16 digit angka.")
            elif lama_ is None and (semua.NIK==nik_baru).any():
                st.error("NIK sudah terdaftar. Gunakan menu Perbarui profil.")
            else:
                nomor = lama_["No_Pendaftaran"] if lama_ is not None else f"KIP2026-{max([int(x.split('-')[-1]) for x in semua.No_Pendaftaran if x.split('-')[-1].isdigit()]+[0])+1:04d}"
                if (fe.baca("penetapan_final", DB).no_pendaftaran==nomor).any():
                    st.error("Data sudah ditetapkan dalam SK dan tidak dapat diubah.")
                else:
                    fe.simpan_pendaftar(pd.DataFrame([{"No_Pendaftaran":nomor,"NIK":nik_baru,"Nama Siswa":nama,**nilai}]), DB, aktor="pendaftar")
                    r = fe.evaluasi_massal(cfg, DB, "pendaftar").set_index("No_Pendaftaran").loc[nomor]
                    st.success(f"Tersimpan. Nomor pendaftaran Anda: {nomor}")
                    st.metric(r.Kategori_FDSS, f"{r.Indeks_Fuzzy:.4f}")
                    st.bar_chart(pd.Series({k:r[k.split()[0]] for k in fe.DIMENSI}))

elif menu.startswith("Operator") and login("operator"):
    d = data()
    t1,t2,t3 = st.tabs(["Verifikasi berkas","Simulasi What-If","Nominasi"])
    with t1:
        st.dataframe(d[KOL+["status_verifikasi","catatan_operator"]], hide_index=True)
        no = st.selectbox("Pilih pendaftar", d.No_Pendaftaran)
        r = d[d.No_Pendaftaran==no].iloc[0]
        st.dataframe(r[[k for k in fe.KOLOM]].astype(str).rename("Data"))
        s = st.radio("Status", ["Terverifikasi","Menunggu Verifikasi","Ditolak"], horizontal=True)
        cat = st.text_input("Catatan lapangan")
        if st.button("Simpan verifikasi"):
            tulis("UPDATE calon_pendaftar SET status_verifikasi=?,catatan_operator=?,updated_at=? WHERE No_Pendaftaran=?", (s,cat,fe.now(),no), f"verifikasi {no}: {s}", "operator")
            if s != "Terverifikasi": tulis("DELETE FROM calon_penerima WHERE no_pendaftaran=?", (no,), f"batal nominasi {no}", "operator")
            st.success("Tersimpan.")
    with t2:
        st.caption("Simulasi saja: aturan resmi tidak berubah.")
        fm = cfg["fuzzy_membership"]
        sl = st.slider("Ambang SANGAT LAYAK", 0.0, 1.0, float(fm["sangat_layak_min"]), 0.01)
        ly = st.slider("Ambang LAYAK (batas lolos)", 0.0, 1.0, float(fm["layak_min"]), 0.01)
        dp = st.slider("Ambang DIPERTIMBANGKAN", 0.0, 1.0, float(fm["dipertimbangkan_min"]), 0.01)
        kuota = st.number_input("Kuota penerima", 1, max(len(d),1), min(30,len(d)))
        if not sl >= ly >= dp: st.error("Urutan ambang harus: Sangat Layak ≥ Layak ≥ Dipertimbangkan.")
        else:
            sim = copy.deepcopy(cfg); sim["fuzzy_membership"] = {"sangat_layak_min":sl,"layak_min":ly,"dipertimbangkan_min":dp}
            s = fe.evaluasi(fe.baca("calon_pendaftar", DB), sim)
            n0 = int((d.Indeks_Fuzzy>=fm["layak_min"]).sum()); n1 = int(((~s.Flag_Gugur)&(s.Indeks_Fuzzy>=ly)).sum())
            a,b = st.columns(2)
            a.metric("Memenuhi ambang lolos", n1, n1-n0); b.metric("Lolos dalam kuota", min(n1,int(kuota)))
            st.bar_chart(s.Kategori_FDSS.value_counts())
    with t3:
        kuota = st.number_input("Kuota nominasi", 1, 500, 30)
        st.caption("Hanya yang terverifikasi, lolos administrasi, dan indeks ≥ ambang LAYAK. Peringkat kembar di batas kuota ikut semua.")
        ok = d[(d.status_verifikasi=="Terverifikasi") & ~d.Flag_Gugur & (d.Indeks_Fuzzy>=cfg["fuzzy_membership"]["layak_min"])]
        ok = ok[fe.peringkat(ok) <= kuota]
        st.dataframe(ok[KOL], hide_index=True)
        if st.button("Ekspor ke calon_penerima"):
            c = fe.koneksi(DB); c.execute("DELETE FROM calon_penerima")
            for r in ok.to_dict("records"):
                c.execute("INSERT INTO calon_penerima VALUES(?,?,?,?,?,?,?)", (r["No_Pendaftaran"],r["Nama Siswa"],r["Pilihan Prodi 1"],r["Indeks_Fuzzy"],int(r["Peringkat"]),"operator",fe.now()))
            fe.catat(c,"operator",f"nominasi {len(ok)}"); c.commit(); c.close(); st.success(f"{len(ok)} kandidat dinominasikan.")

elif menu.startswith("Admin") and login("admin"):
    t1,t2,t3,t4 = st.tabs(["Editor bobot","Penetapan SK","Analisis sensitivitas","Data & audit"])
    with t1:
        bk, bu = cfg["bobot_khusus"], cfg["bobot_prioritas_umum"]
        flat = {**{f"khusus:{k}":bk[k] for k in ("aktif_dtsen","no_kip","no_kks")}, **{f"desil:{k}":v for k,v in bk["desil"].items()},
                **{f"prioritas:{k}":v for k,v in bu.items()}, **{f"jarak:{k}":v for k,v in cfg["jarak"].items()}, **{f"pengali:{k}":v for k,v in cfg["pengali"].items()}}
        ed = st.data_editor(pd.DataFrame({"Parameter":flat.keys(),"Nilai":[float(v) for v in flat.values()]}), disabled=["Parameter"], hide_index=True)
        lo,hi = fe.skor_min_max(cfg); st.caption(f"SKOR_MIN = {lo:g} · SKOR_MAX = {hi:g} (dihitung dinamis)")
        a,b = st.columns(2)
        if a.button("Simpan aturan (auto-backup)"):
            if ed.Nilai.isna().any() or (ed.Nilai<0).any(): st.error("Nilai harus diisi dan tidak negatif.")
            else:
                new = copy.deepcopy(cfg)
                for k,v in zip(ed.Parameter, ed.Nilai):
                    g,n = k.split(":"); v = float(v)
                    {"khusus":new["bobot_khusus"],"desil":new["bobot_khusus"]["desil"],"prioritas":new["bobot_prioritas_umum"],"jarak":new["jarak"],"pengali":new["pengali"]}[g][n] = v
                new["last_updated"] = fe.now()
                BACKUP.mkdir(exist_ok=True)
                shutil.copy2(RULES, BACKUP/f"rules_config_{datetime.now():%Y%m%d_%H%M%S_%f}.json")
                RULES.write_text(json.dumps(new, indent=4), encoding="utf-8")
                fe.evaluasi_massal(new, DB, "admin"); st.rerun()
        if b.button("Batch Re-Evaluation"):
            st.success(f"{len(fe.evaluasi_massal(cfg, DB, 'admin'))} data dievaluasi ulang pada {fe.now()}.")
    with t2:
        cp = fe.baca("calon_penerima", DB); st.dataframe(cp, hide_index=True)
        nomor = st.text_input("Nomor SK", "001/SK-KIP/UNIVED/2026")
        if st.button("Terbitkan SK") :
            if cp.empty or not nomor.strip(): st.error("Belum ada nominasi atau nomor SK kosong.")
            else:
                for r in cp.to_dict("records"):
                    tulis("INSERT OR IGNORE INTO penetapan_final VALUES(?,?,?,?,?,?,?)", (r["no_pendaftaran"],nomor,r["nama_siswa"],r["prodi"],r["indeks_fuzzy"],"admin",fe.now()), f"SK {r['no_pendaftaran']}", "admin")
                st.success("SK diterbitkan.")
        st.dataframe(fe.baca("penetapan_final", DB), hide_index=True)
    with t3:
        tab, rho = fe.analisis(fe.baca("calon_pendaftar", DB), cfg)
        kol = ["Nama Siswa","S1 Baseline","S2 Ekonomi","S3 Pelosok","SAW"]
        top = tab[~tab.Flag_Gugur].sort_values("S1 Baseline").head(10)[kol]
        st.dataframe(top, hide_index=True); st.write("Korelasi Spearman (ρ)"); st.dataframe(rho)
        st.line_chart(top.set_index("Nama Siswa").T.astype(float))
        st.caption("Sumbu vertikal = nomor peringkat (angka kecil lebih baik).")
    with t4:
        up = st.file_uploader("Impor Excel pendaftar (.xlsx)", type=["xlsx"])
        if up and st.button("Impor"):
            u = pd.read_excel(up, dtype={"NIK":str})
            if "No_Pendaftaran" not in u or u.No_Pendaftaran.isna().any() or u.No_Pendaftaran.duplicated().any():
                st.error("Kolom No_Pendaftaran wajib ada, terisi, dan unik.")
            else:
                st.dataframe(fe.bersihkan(u)[1], hide_index=True)
                fe.simpan_pendaftar(u, DB, aktor="admin"); fe.evaluasi_massal(cfg, DB, "admin"); st.success("Data diimpor.")
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            data().drop(columns="Rincian_JSON").to_excel(w, sheet_name="Evaluasi", index=False)
            for t in ("calon_penerima","penetapan_final","audit_trail"): fe.baca(t, DB).to_excel(w, sheet_name=t, index=False)
        st.download_button("Ekspor laporan Excel", buf.getvalue(), "Laporan_KIP_Unived.xlsx")
        st.dataframe(fe.baca("audit_trail", DB).iloc[::-1], hide_index=True)
