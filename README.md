# SPK-FDSS-KIP-UNIVED
Sistem Pendukung Keputusan KIP Kuliah (Fuzzy, 15 kriteria). Alysha Dwi Rahayu - 2431022 - SI 5A.

## Arsitektur
`rules_config.json` -> `fdss_engine.py` (cleaning, pakar, fuzzy, ranking, SAW) -> SQLite WAL -> `app.py` (4 portal).

## Menjalankan
    pip install -r requirements.txt
    streamlit run app.py

## Akun demo
admin / adminunived2026, operator / unived2026. Akun ini terlihat publik; ganti sebelum dipakai dengan data asli.

## Catatan
- Data bawaan adalah simulasi. Untuk data asli, letakkan Data_Pendaftar_KIP_Unived.xlsx di folder ini sebelum aplikasi pertama dijalankan, atau impor lewat portal Admin. Jangan unggah data pribadi asli ke repositori publik.
- Di Streamlit Community Cloud, SQLite dan perubahan aturan dapat hilang saat aplikasi di-restart.

## Link Streamlit
(isi setelah deploy)
