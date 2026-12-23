# Laporan Evaluasi & Rekomendasi UAS SPK
Alysha Dwi Rahayu - NPM 2431022 - Sistem Informasi 5A - Universitas Lembah Dempo

## A. Audit kode baseline
1. SKOR_MIN/SKOR_MAX = 115/810 ditulis tetap. Jika bobot no_kip dinaikkan menjadi 150 atau kriteria ditambah, skor melewati 810 lalu terpotong np.clip menjadi 1,0 sehingga kandidat berbeda tampak sama. Nilai minimum baseline juga keliru: dari aturannya sendiri minimum 14 kriteria adalah 160, bukan 115.
2. Rumus dinamis: SKOR_MIN = jumlah min(poin yang mungkin) tiap kriteria; SKOR_MAX = jumlah maks(poin yang mungkin) tiap kriteria, dengan poin dibaca dari cfg dan dikali pengali. Kriteria biner (DTSEN, KIP, KKS) bernilai min 0 dan maks = bobot; desil lolos min = bobot desil 4 dan maks = bobot desil 1. Konfigurasi standar 15 kriteria: 170 sampai 840.
3. Bug tambahan Luas Tanah: pencarian teks '0 m2' juga cocok dengan '50 m2', '100 m2' dan '200 m2', sehingga hampir semua pendaftar mendapat poin P1. Sudah diperbaiki, maka skor berbeda dari keluaran notebook lama.
4. Data: nilai kosong, spasi ganda, huruf besar-kecil dan typo 'Provensi' dibersihkan tanpa menghapus baris. Data kosong diberi poin terendah dan perlu diverifikasi.
5. Peringkat lama memakai nomor indeks sehingga skor kembar tidak adil. Kini rank method='min' atas Indeks_Fuzzy lalu Skor_Pakar; yang gugur berstatus GUGUR ADMINISTRATIF.

## Ketepatan metode
SAW dan TOPSIS memakai nilai crisp dan bersifat kompensatoris: keunggulan satu aspek dapat menutup aspek lain secara linear. Penghasilan orang tua dan kondisi hunian memiliki batas yang kabur; FDSS memberi derajat keanggotaan rendah/sedang/tinggi yang beralih bertahap. Kategori akhir tetap memakai ambang, sehingga kasus dekat batas perlu visitasi.

Model: empat dimensi C1-C4 (tiap dimensi dinormalisasi dinamis), himpunan trapmf/trimf, aturan 'jika Ci tinggi maka kelayakan tinggi' (dan seterusnya), implikasi product, agregasi aditif berbobot porsi poin maksimum dimensi, defuzzifikasi centroid, lalu diskalakan agar profil terendah = 0 dan tertinggi = 1. Ambang: 0,75 / 0,55 / 0,40.

## D. Analisis sensitivitas
Data: 80 pendaftar simulasi dari generator notebook (seed 42); kolom jarak juga simulasi. S2: pekerjaan dan penghasilan x1,5 serta KIP/KKS x0,7. S3: jarak x2.

| Nama Siswa | S1 Baseline | S2 Ekonomi | S3 Pelosok | SAW |
|---|---|---|---|---|
| Calon Mahasiswa 1 | 1 | 1 | 5 | 1 |
| Calon Mahasiswa 24 | 2 | 2 | 1 | 7 |
| Calon Mahasiswa 25 | 3 | 4 | 2 | 8 |
| Calon Mahasiswa 67 | 4 | 5 | 3 | 5 |
| Calon Mahasiswa 75 | 5 | 3 | 4 | 4 |
| Calon Mahasiswa 20 | 6 | 7 | 8 | 5 |
| Calon Mahasiswa 76 | 7 | 9 | 10 | 12 |
| Calon Mahasiswa 47 | 8 | 6 | 7 | 12 |
| Calon Mahasiswa 39 | 9 | 13 | 9 | 8 |
| Calon Mahasiswa 4 | 10 | 11 | 6 | 11 |

Spearman (kandidat lolos):

| Skenario | S1 Baseline | S2 Ekonomi | S3 Pelosok | SAW |
|---|---|---|---|---|
| S1 Baseline | 1.0 | 0.9531 | 0.9882 | 0.9658 |
| S2 Ekonomi | 0.9531 | 1.0 | 0.9473 | 0.9099 |
| S3 Pelosok | 0.9882 | 0.9473 | 1.0 | 0.9521 |
| SAW | 0.9658 | 0.9099 | 0.9521 | 1.0 |

![grafik](sensitivitas.png)

S1-S2 rho 0.9531: 8 dari Top-10 bertahan, rata-rata geser 4,0 peringkat (maksimum 17). S1-S3 rho 0.9882: seluruh Top-10 bertahan, rata-rata geser 2,1 (maksimum 10). Model stabil secara umum, tetapi kebijakan bobot ekonomi tetap dapat mengubah nasib individu di sekitar batas kuota.

## FDSS vs SAW (pergeseran peringkat)
| Nama Siswa | S1 Baseline | SAW | C1 | C2 | C3 | C4 |
|---|---|---|---|---|---|---|
| Calon Mahasiswa 24 | 2 | 7 | 0.8095 | 0.6111 | 0.6842 | 0.6923 |
| Calon Mahasiswa 8 | 16 | 2 | 1.0 | 0.3333 | 0.5789 | 0.3846 |
| Calon Mahasiswa 2 | 17 | 2 | 1.0 | 0.3889 | 0.5789 | 0.3077 |

Calon Mahasiswa 8 dan 2 berada di peringkat 2 pada SAW tetapi 16 dan 17 pada FDSS. Keduanya sempurna di administrasi (C1 = 1,00) namun kerentanan ekonomi orang tua rendah (C2 = 0,33 dan 0,39). SAW terus menambah nilai dari administrasi sehingga menutup C2, sedangkan pada FDSS keanggotaan 'tinggi' sudah penuh di atas 0,8, sehingga kelebihan itu tidak menutup kelemahan lain. Calon Mahasiswa 24 naik dari 7 (SAW) ke 2 karena cukup kuat di semua dimensi. FDSS dinilai lebih adil jika kebijakan kampus mengutamakan kerentanan yang merata; ini pertimbangan kebijakan, bukan pembuktian matematis.

## Ringkasan eksekutif
Kepada Rektor dan Wakil Rektor Bidang Kemahasiswaan. Dari 80 data simulasi, 16 gugur administratif (desil 5-10), 17 Sangat Layak, 14 Layak, 23 Dipertimbangkan, dan 10 Kurang Layak.

Kuota yang disarankan adalah 31 penerima (indeks minimal 0,55): 17 Sangat Layak sebagai prioritas pertama dan 14 Layak setelah berkas diverifikasi. Jika alokasi pemerintah lebih kecil, gunakan urutan peringkat; jika lebih besar, ambil dari zona abu-abu setelah visitasi.

Seluruh 23 kandidat Dipertimbangkan (0,40 - <0,55) disarankan divisitasi: cek penghasilan aktual, kepemilikan rumah, luas hunian, listrik, air, MCK, tanggungan dan jarak. Libatkan minimal dua petugas, dokumentasikan foto dan berita acara, lalu lakukan evaluasi ulang.

Angka di atas berasal dari data simulasi sehingga harus dihitung ulang dengan data pendaftar asli sebelum dipakai untuk keputusan.
