"""Mesin pakar 15 kriteria + FDSS (fuzzy, centroid), data cleaning, database, sensitivitas & SAW."""
import copy, hashlib, json, re, sqlite3
from datetime import datetime
import numpy as np
import pandas as pd

now = lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
JARAK = "Jarak Pusat Kota (KM)"
VOCAB = {
 "Asal Sekolah": ["SMAN 1 Pagar Alam","SMAN 2 Pagar Alam","SMKN 1 Pagar Alam","MAN 1 Pagar Alam","SMAS Muhammadiyah Pagar Alam"],
 "Pilihan Prodi 1": ["Informatika","Sistem Informasi","Manajemen","Akuntansi","Bisnis Digital"],
 "Aktif DTSEN": ["Aktif","Tidak Aktif"],
 "Desil DTSEN": ["Desil 1","Desil 2","Desil 3","Desil 4","Desil 5","Desil 7"],
 "No. KIP": ["KIP-771209","KIP-882310","-"], "No. KKS": ["KKS-99102","KKS-44120","-"],
 "Pekerjaan Ayah": ["Belum / Tidak Bekerja","Buruh Harian Lepas","Buruh Tani / Perkebunan","Mekanik","Sopir","Tukang Batu","Tukang Kayu","Pedagang","Petani / Pekebun","Guru","Karyawan Swasta","Karyawan Honorer","Pensiunan"],
 "Pekerjaan Ibu": ["Ibu Rumah Tangga","Belum / Tidak Bekerja","Buruh Tani / Perkebunan","Pembantu Rumah Tangga","Tukang Jahit","Penata Rias","Pedagang","Petani / Pekebun","Guru","Bidan","Karyawan Honorer"],
 "Penghasilan Ayah": ["Tidak Berpenghasilan","< Rp 1.000.000 / bulan","Rp 1.000.000 – Rp 2.500.000 / bulan","Rp 2.500.001 – Rp 4.000.000 / bulan","> Rp 4.000.000 / bulan"],
 "Kepemilikan Rumah": ["Bebas Sewa / Menumpang","Kontrak / Sewa","Milik Sendiri","Rumah Dinas"],
 "Sumber Listrik": ["Tidak Ada Listrik","Menumpang (Sambungan dari pihak lain)","Genset / Mandiri","PLN"],
 "Luas Tanah": ["Tidak Memiliki Tanah (0 M2)","Sangat Sempit / Padat (< 50 M2)","Sederhana / Standar Subsidi (50-100 M2)","Menengah Luas (101-200 M2)","Sangat Luas (> 200 M2)"],
 "Luas Bangunan": ["Sangat Sempit / Hunian Darurat (< 21 M2)","Kecil / Standar MBR (21 - 36 M2)","Sederhana Menengah (37-60 M2)","Menengah Luas (61-100 M2)","Besar (> 100 M2)"],
 "Sumber Air": ["Mata Air","Sungai / Danau / Waduk","Air Hujan","Sumur Gali Terlindung","Sumur Bor / Pompa Listrik","Leding / PDAM"],
 "MCK": ["Berbagi Pakai","Kepemilikan Sendiri Diluar","Kepemilikan Sendiri Didalam"],
 "Prestasi Siswa": ["Tingkat Nasional","Tingkat Provinsi","Tingkat Kabupaten/Kota","Tingkat Sekolah","Tidak Ada Prestasi"],
 "Jumlah Tanggungan": [">6","5","4","3","2","1"]}
VOCAB["Penghasilan Ibu"] = VOCAB["Penghasilan Ayah"]
KOLOM = ["No_Pendaftaran","NIK","Nama Siswa"] + [k for k in VOCAB if k != "Penghasilan Ibu"]
KOLOM.insert(KOLOM.index("Penghasilan Ayah")+1, "Penghasilan Ibu")
KOLOM.append(JARAK)

def buat_data(n=80):
    """Generator dataset asli notebook (seed 42) + kolom jarak (RNG terpisah agar data lama tidak berubah)."""
    r = np.random.RandomState(42)
    d = {"No_Pendaftaran":[f"KIP2026-{i+1:04d}" for i in range(n)], "NIK":[f"167201{1000000000+i}" for i in range(n)],
         "Nama Siswa":[f"Calon Mahasiswa {i+1}" for i in range(n)]}
    P = {"Aktif DTSEN":[.65,.35], "Desil DTSEN":[.25,.25,.2,.15,.1,.05], "No. KIP":[.35,.25,.4], "No. KKS":[.3,.2,.5], "Prestasi Siswa":[.05,.1,.15,.2,.5]}
    for k in KOLOM[3:-1]:
        d[k] = r.choice(VOCAB[k], n, p=P.get(k))
    d[JARAK] = np.random.RandomState(2026).randint(1, 61, n)
    return pd.DataFrame(d)

def bersihkan(df):
    """Deteksi NaN, rapikan spasi, seragamkan huruf & typo, isi teks kosong. Baris tidak pernah dihapus."""
    df = df.copy()
    df.columns = [" ".join(str(c).split()) for c in df.columns]
    if "Sumber Bangunan" in df and "Luas Bangunan" not in df:
        df = df.rename(columns={"Sumber Bangunan":"Luas Bangunan"})
    for k in KOLOM:
        if k not in df: df[k] = np.nan
    kosong = df[KOLOM].replace(r"^\s*$", np.nan, regex=True).isna().sum()
    diubah = 0
    for k in KOLOM[:-1]:
        kanon = {v.lower(): v for v in VOCAB.get(k, [])}
        def rapi(v):
            if pd.isna(v) or not str(v).strip(): return "Tidak Diketahui"
            s = " ".join(str(v).split())
            if k in ("NIK","Jumlah Tanggungan"): s = re.sub(r"\.0$", "", s)
            s = re.sub("provensi", "Provinsi", s, flags=re.I)
            if k == "Nama Siswa": return s.title() if s.isupper() or s.islower() else s
            return kanon.get(s.lower(), s)
        baru = df[k].map(rapi)
        diubah += int((df[k].notna() & (baru.astype(str) != df[k].astype(str))).sum())
        df[k] = baru
    df[JARAK] = pd.to_numeric(df[JARAK].astype(str).str.replace(",", ".").str.extract(r"(\d+\.?\d*)")[0], errors="coerce")
    lap = pd.DataFrame({"Kolom":KOLOM, "Sel_Kosong":kosong.values})
    lap.attrs["diubah"] = diubah
    return df, lap

DEFAULT_CFG = {
 "version":"4.0.0-FDSS", "institution":"Universitas Lembah Dempo", "last_updated":"2026-12-23 00:00:00",
 "bobot_khusus":{"aktif_dtsen":100,"no_kip":100,"no_kks":100,"desil":{"1":150,"2":100,"3":70,"4":30}},
 "bobot_prioritas_umum":{"P1":30,"P2":25,"P3":20,"P4":15,"P5":10,"P6":5},
 "skema":{"pekerjaan_ayah":6,"pekerjaan_ibu":6,"penghasilan_ayah":5,"penghasilan_ibu":5,"rumah":4,"listrik":4,"tanah":5,"bangunan":5,"air":4,"mck":3,"prestasi":5,"tanggungan":6},
 "jarak":{"P1":30,"P2":25,"P3":20,"P4":15,"P5":10},
 "pengali":{"pekerjaan":1.0,"penghasilan":1.0,"jarak":1.0},
 "fuzzy_sets":{"rendah":[0,0,0.2,0.45],"sedang":[0.2,0.5,0.8],"tinggi":[0.55,0.8,1,1]},
 "fuzzy_membership":{"sangat_layak_min":0.75,"layak_min":0.55,"dipertimbangkan_min":0.40}}
DIMENSI = {"C1 Administrasi & Desil":["aktif_dtsen","desil","no_kip","no_kks"],
 "C2 Ekonomi Orang Tua":["pekerjaan_ayah","pekerjaan_ibu","penghasilan_ayah","penghasilan_ibu"],
 "C3 Hunian & Sanitasi":["rumah","listrik","tanah","bangunan","air","mck"],
 "C4 Tanggungan, Prestasi & Jarak":["tanggungan","prestasi","jarak"]}

def _ada(t, *kata): return any(k in t for k in kata)

def _level(krit, t):
    """Teks -> tingkat prioritas 1..6."""
    if krit.startswith("pekerjaan"):
        if _ada(t,"belum","tidak bekerja") or (krit.endswith("ibu") and t=="ibu rumah tangga"): return 1
        if _ada(t,"buruh","harian lepas","pembantu"): return 2
        if _ada(t,"tukang","tabib","paraji","mekanik","sopir","pandai besi","penata","seniman","ustadz","mubaligh"): return 3
        if _ada(t,"perdagangan","pedagang","petani","pekebun","peternak","nelayan","perikanan","industri","konstruksi","transportasi"): return 4
        if _ada(t,"guru","perawat","bidan","karyawan","swasta","honorer","tata usaha","operator","wartawan","pensiunan"): return 5
        return 6
    if krit.startswith("penghasilan"):
        if "tidak berpenghasilan" in t: return 1
        if _ada(t,"<","kurang"): return 2
        if "2.500.001" in t: return 4
        if "1.000.000" in t and "2.500.000" in t: return 3
        return 5
    aturan = {
     "rumah":[("bebas sewa","menumpang"),("kontrak","sewa"),("milik sendiri",)],
     "listrik":[("tidak ada",),("menumpang",),("genset","mandiri")],
     # urutan & kata kunci ini memperbaiki bug baseline: "0 m2" juga cocok dengan "100 m2", "50 m2", "200 m2"
     "tanah":[("tidak memiliki","(0 m2)"),("sangat sempit","< 50"),("50-100","sederhana"),("101-200","menengah")],
     "bangunan":[("< 21","sangat sempit","darurat"),("21 - 36","21-36","kecil"),("37-60","sederhana"),("61-100","menengah")],
     "air":[("mata air","sungai","danau","waduk","hujan"),("sumur gali","terlindung"),("bor","pompa","isi ulang")],
     "mck":[("berbagi",),("diluar","di luar")],
     "prestasi":[("nasional",),("provinsi",),("kabupaten","kota"),("sekolah",)]}
    if krit == "tanggungan":
        m = re.search(r"\d+", t)
        if not m: return 6
        return 1 if int(m[0]) >= 6 else 7-int(m[0]) if int(m[0]) >= 2 else 6
    if krit == "tanah" and t.strip() == "0 m2": return 1
    for i, kata in enumerate(aturan[krit], 1):
        if _ada(t, *kata): return i
    return len(aturan[krit]) + 1

def rentang(cfg):
    """(min,max) poin setiap kriteria, dibaca dinamis dari cfg."""
    bk, bu, m = cfg["bobot_khusus"], cfg["bobot_prioritas_umum"], cfg["pengali"]
    out = {k:(0, bk[k]) for k in ("aktif_dtsen","no_kip","no_kks")}
    out["desil"] = (min(bk["desil"].values()), max(bk["desil"].values()))
    for k, n in cfg["skema"].items():
        v = [bu[f"P{i}"]*m.get(k.split("_")[0],1) for i in range(1,n+1)]
        out[k] = (min(v), max(v))
    v = [x*m.get("jarak",1) for x in cfg["jarak"].values()]
    out["jarak"] = (min(v), max(v))
    return out

def skor_min_max(cfg):
    r = rentang(cfg)
    return sum(a for a,_ in r.values()), sum(b for _,b in r.values())

def poin(row, cfg):
    bk, bu, m = cfg["bobot_khusus"], cfg["bobot_prioritas_umum"], cfg["pengali"]
    teks = lambda k: " ".join(str(row.get(k,"")).lower().split())
    p, alasan = {}, ""
    p["aktif_dtsen"] = bk["aktif_dtsen"] if teks("Aktif DTSEN")=="aktif" else 0
    for k, col in (("no_kip","No. KIP"),("no_kks","No. KKS")):
        p[k] = 0 if teks(col) in ("-","","0","nan","none","tidak diketahui","tidak ada") else bk[k]
    ds = re.search(r"\d+", teks("Desil DTSEN")); d = int(ds[0]) if ds else None
    p["desil"] = bk["desil"].get(str(d), 0)
    if d is not None and d >= 5: alasan = f"Desil {d} (Desil 5-10 tidak memenuhi syarat)"
    kolom = {"pekerjaan_ayah":"Pekerjaan Ayah","pekerjaan_ibu":"Pekerjaan Ibu","penghasilan_ayah":"Penghasilan Ayah","penghasilan_ibu":"Penghasilan Ibu",
             "rumah":"Kepemilikan Rumah","listrik":"Sumber Listrik","tanah":"Luas Tanah","bangunan":"Luas Bangunan","air":"Sumber Air","mck":"MCK",
             "prestasi":"Prestasi Siswa","tanggungan":"Jumlah Tanggungan"}
    for k, col in kolom.items():
        t = teks(col); n = cfg["skema"][k]
        lv = n if t in ("tidak diketahui","nan","") else min(_level(k,t), n)   # data kosong = prioritas terendah
        p[k] = bu[f"P{lv}"]*m.get(k.split("_")[0],1)
    j = pd.to_numeric(row.get(JARAK), errors="coerce")
    lv = "P5" if pd.isna(j) else "P1" if j>30 else "P2" if j>20 else "P3" if j>10 else "P4" if j>=5 else "P5"
    p["jarak"] = cfg["jarak"][lv]*m.get("jarak",1)
    return p, alasan

# ---------- Fuzzy ----------
X = np.linspace(0, 1, 1001)
def trapmf(x,a,b,c,d):
    x = np.asarray(x, float)
    naik = (x-a)/(b-a) if b>a else (x>=a).astype(float)
    turun = (d-x)/(d-c) if d>c else (x<=d).astype(float)
    return np.clip(np.minimum(naik, turun), 0, 1)
def trimf(x,a,b,c): return trapmf(x,a,b,b,c)

def _fuzzifikasi(x, cfg):
    s = cfg["fuzzy_sets"]
    return [float(trapmf(x,*s["rendah"])), float(trimf(x,*s["sedang"])), float(trapmf(x,*s["tinggi"]))]

def _centroid(xs, w, cfg):
    s = cfg["fuzzy_sets"]
    out = [trapmf(X,*s["rendah"]), trimf(X,*s["sedang"]), trapmf(X,*s["tinggi"])]
    agg = np.zeros_like(X)
    for x, wi in zip(xs, w):                    # aturan: JIKA Ci rendah/sedang/tinggi MAKA kelayakan idem
        for mu, o in zip(_fuzzifikasi(x,cfg), out):
            agg += wi*mu*o                      # implikasi product, agregasi aditif berbobot
    return float((X*agg).sum()/agg.sum())

def nilai(row, cfg):
    p, alasan = poin(row, cfg); r = rentang(cfg)
    xs, w = [], []
    for ks in DIMENSI.values():
        lo, hi = sum(r[k][0] for k in ks), sum(r[k][1] for k in ks)
        xs.append(float(np.clip((sum(p[k] for k in ks)-lo)/(hi-lo) if hi>lo else 0, 0, 1))); w.append(hi)
    w = np.array(w)/sum(w)
    lo, hi = _centroid([0]*4,w,cfg), _centroid([1]*4,w,cfg)
    idx = 0.0 if alasan else round(float(np.clip((_centroid(xs,w,cfg)-lo)/(hi-lo),0,1)),4)
    fm = cfg["fuzzy_membership"]
    kat = ("TIDAK MEMENUHI SYARAT" if alasan else "SANGAT LAYAK" if idx>=fm["sangat_layak_min"] else
           "LAYAK" if idx>=fm["layak_min"] else "DIPERTIMBANGKAN" if idx>=fm["dipertimbangkan_min"] else "KURANG LAYAK")
    return {"Skor_Pakar":round(sum(p.values()),2), "Indeks_Fuzzy":idx, "Kategori_FDSS":kat, "Flag_Gugur":bool(alasan),
            "Keterangan_Pakar":alasan or "Memenuhi Syarat Administratif",
            **{k.split()[0]:round(x,4) for k,x in zip(DIMENSI,xs)}, "Rincian_JSON":json.dumps(p)}

def peringkat(df, kolom="Indeks_Fuzzy"):
    """Peringkat method='min' atas (Indeks, Skor_Pakar); yang gugur tidak diberi nomor."""
    ok = ~df["Flag_Gugur"]
    kunci = (df.loc[ok,kolom].round(4)*1e7).round() + df.loc[ok,"Skor_Pakar"]/1e3
    return kunci.rank(ascending=False, method="min").reindex(df.index).astype("Int64")

def evaluasi(df, cfg):
    h = pd.DataFrame([nilai(r,cfg) for r in df.to_dict("records")], index=df.index)
    out = pd.concat([df, h], axis=1)
    out["Peringkat"] = peringkat(out)
    out["Status_Peringkat"] = np.where(out["Flag_Gugur"], "GUGUR ADMINISTRATIF", "VALID")
    return out.sort_values(["Flag_Gugur","Peringkat","No_Pendaftaran"]).reset_index(drop=True)

# ---------- Sensitivitas & SAW ----------
def skenario(cfg):
    s2, s3 = copy.deepcopy(cfg), copy.deepcopy(cfg)
    s2["pengali"]["pekerjaan"] *= 1.5; s2["pengali"]["penghasilan"] *= 1.5
    for k in ("no_kip","no_kks"): s2["bobot_khusus"][k] *= 0.7
    s3["pengali"]["jarak"] *= 2.0
    return {"S1 Baseline":cfg, "S2 Ekonomi":s2, "S3 Pelosok":s3}

def saw(df, cfg):
    r = rentang(cfg); total = sum(b for _,b in r.values())
    v = []
    for row in df.to_dict("records"):
        p,_ = poin(row,cfg)
        v.append(sum((p[k]/r[k][1])*(r[k][1]/total) for k in r if r[k][1]))
    return pd.Series(v, index=df.index).round(4)

def analisis(df, cfg):
    """Tabel peringkat semua skenario + SAW, dan matriks Spearman (kandidat lolos)."""
    t = None
    for nama, c in skenario(cfg).items():
        e = evaluasi(df,c).set_index("No_Pendaftaran")
        if t is None:
            t = e[["Nama Siswa","Flag_Gugur","C1","C2","C3","C4"]].copy()
            base = e
        t[f"Indeks {nama}"] = e["Indeks_Fuzzy"]; t[nama] = e["Peringkat"]
    base = base.copy(); base["SAW"] = saw(base, cfg)
    t["Nilai SAW"] = base["SAW"]; t["SAW"] = peringkat(base,"SAW")
    lolos = t[~t["Flag_Gugur"]]
    rank = lolos[["S1 Baseline","S2 Ekonomi","S3 Pelosok","SAW"]].astype(float).rank()
    return t, rank.corr().round(4)

# ---------- Database ----------
def hash_aturan(cfg):
    c = json.loads(json.dumps({k:v for k,v in cfg.items() if k!="last_updated"}), parse_int=float)
    return hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest()

def hash_pwd(p): return hashlib.sha256(p.encode()).hexdigest()

def koneksi(path="data_kip.db"):
    c = sqlite3.connect(path, timeout=30)
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA busy_timeout=30000")
    return c

def init_db(path="data_kip.db"):
    c = koneksi(path)
    kol = ", ".join(f'"{k}" {"REAL" if k==JARAK else "TEXT"}{" PRIMARY KEY" if k=="No_Pendaftaran" else ""}' for k in KOLOM)
    c.executescript(f"""
    CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, password_hash TEXT, role TEXT);
    CREATE TABLE IF NOT EXISTS calon_pendaftar({kol}, status_verifikasi TEXT DEFAULT 'Menunggu Verifikasi', catatan_operator TEXT DEFAULT '', updated_at TEXT);
    CREATE TABLE IF NOT EXISTS hasil_evaluasi_fdss(no_pendaftaran TEXT PRIMARY KEY, skor_pakar REAL, indeks_fuzzy REAL, kategori TEXT, flag_gugur INTEGER, peringkat INTEGER, keterangan TEXT, rincian_json TEXT, evaluated_at TEXT);
    CREATE TABLE IF NOT EXISTS calon_penerima(no_pendaftaran TEXT PRIMARY KEY, nama_siswa TEXT, prodi TEXT, indeks_fuzzy REAL, peringkat INTEGER, diverifikasi_oleh TEXT, tanggal_nominasi TEXT);
    CREATE TABLE IF NOT EXISTS penetapan_final(no_pendaftaran TEXT PRIMARY KEY, nomor_sk TEXT, nama_siswa TEXT, prodi TEXT, indeks_fuzzy REAL, ditetapkan_oleh TEXT, tanggal_penetapan TEXT);
    CREATE TABLE IF NOT EXISTS audit_trail(waktu TEXT, aktor TEXT, aksi TEXT);
    CREATE TABLE IF NOT EXISTS meta(kunci TEXT PRIMARY KEY, nilai TEXT);""")
    for u,p,r in (("admin","adminunived2026","admin"),("operator","unived2026","operator")):
        c.execute("INSERT OR IGNORE INTO users VALUES(?,?,?)",(u,hash_pwd(p),r))
    c.commit(); c.close()

def catat(c, aktor, aksi): c.execute("INSERT INTO audit_trail VALUES(?,?,?)",(now(),aktor,aksi))

def simpan_pendaftar(df, path="data_kip.db", status="Menunggu Verifikasi", aktor="sistem"):
    df,_ = bersihkan(df); c = koneksi(path)
    kol = ",".join(f'"{k}"' for k in KOLOM)
    for row in df[KOLOM].astype(object).where(df[KOLOM].notna(), None).values.tolist():
        no = row[0]
        if c.execute("SELECT 1 FROM penetapan_final WHERE no_pendaftaran=?",(no,)).fetchone(): continue
        c.execute(f"INSERT OR REPLACE INTO calon_pendaftar({kol},status_verifikasi,updated_at) VALUES({','.join('?'*(len(KOLOM)+2))})",[*row,status,now()])
        c.execute("DELETE FROM calon_penerima WHERE no_pendaftaran=?",(no,))
    catat(c, aktor, f"simpan {len(df)} data pendaftar"); c.commit(); c.close()

def baca(tabel, path="data_kip.db"):
    c = koneksi(path); d = pd.read_sql(f"SELECT * FROM {tabel}", c); c.close(); return d

def evaluasi_massal(cfg, path="data_kip.db", aktor="sistem"):
    e = evaluasi(baca("calon_pendaftar",path), cfg); c = koneksi(path); t = now()
    h = hash_aturan(cfg)
    lama = c.execute("SELECT nilai FROM meta WHERE kunci='hash_aturan'").fetchone()
    if lama and lama[0] != h: c.execute("DELETE FROM calon_penerima")   # aturan berubah: nominasi diulang
    for r in e.to_dict("records"):
        c.execute("INSERT OR REPLACE INTO hasil_evaluasi_fdss VALUES(?,?,?,?,?,?,?,?,?)",(r["No_Pendaftaran"],r["Skor_Pakar"],r["Indeks_Fuzzy"],r["Kategori_FDSS"],
                  int(r["Flag_Gugur"]),None if pd.isna(r["Peringkat"]) else int(r["Peringkat"]),r["Keterangan_Pakar"],r["Rincian_JSON"],t))
    c.execute("INSERT OR REPLACE INTO meta VALUES('hash_aturan',?)",(h,))
    catat(c, aktor, f"batch re-evaluation {len(e)} data"); c.commit(); c.close()
    return e
