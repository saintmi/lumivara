# Panduan Operasional Coretax DJP — Basis Pengetahuan RAG

**Corpus:** `coretax-user-operations`  
**Bahasa:** Indonesia  
**Snapshot riset:** 31 Desember 2026  
**Sumber primer operasional:** DJP / pajak.go.id / stats.pajak.go.id  
**Status:** initial curated corpus; source URLs verified, binary acquisition and exhaustive article crawl still open.

## 1. Tujuan dan batas penggunaan

Dokumen ini menjadi panduan operasional bagi Wajib Pajak Orang Pribadi, Badan, bendahara/instansi pemerintah, pengurus, PIC, pegawai, kuasa, dan konsultan yang menggunakan Coretax DJP. Fokusnya adalah *bagaimana menggunakan fitur*, prasyarat, alur, status, kesalahan umum, dan cara mencari bantuan.

Pisahkan tiga jenis jawaban:
1. **Panduan penggunaan:** langkah antarmuka dan alur proses dari manual/FAQ resmi DJP.
2. **Penjelasan hukum:** hak, kewajiban, tarif, tenggat, syarat fasilitas, dan akibat hukum. Jawaban ini wajib dirujuk ke peraturan yang berlaku untuk masa pajak/tanggal kejadian.
3. **Diagnosis teknis:** error, status proses, integrasi, atau gangguan sistem. Jangan mengarang penyebab; gunakan gejala, pemeriksaan bertahap, dan eskalasi.

Panduan antarmuka dapat berubah tanpa perubahan peraturan. Jangan menganggap tangkapan layar/manual edisi 2024/2025 pasti identik dengan UI Desember 2026. Saat label menu berbeda, gunakan nama fitur/proses sebagai petunjuk dan konfirmasi di portal terbaru.

**Portal produksi:** https://coretaxdjp.pajak.go.id/  
**Pusat FAQ resmi:** https://www.pajak.go.id/id/coretaxpedia  
**Pusat panduan/manual:** https://www.pajak.go.id/id/reformdjp/coretax  
**Portal layanan WP:** https://www.pajak.go.id/portal-layanan-wp/  
**Simulator edukasi:** https://spt-simulasi.pajak.go.id/

Jangan pernah meminta atau menyimpan password, OTP, passphrase, recovery code, token, atau kredensial pengguna. Jangan mendorong pengguna mengirim data NPWP/NIK lengkap, rekening, bukti potong, faktur, atau dokumen pajak sensitif ke kanal publik/AI yang tidak disetujui.

## 2. Peta fitur Coretax

DJP menjelaskan Coretax sebagai sistem administrasi perpajakan terintegrasi yang mencakup registrasi, pelaporan SPT, pembayaran, layanan administrasi, pemeriksaan dan penagihan. Peta fitur yang relevan untuk bantuan pengguna:

| Domain | Fitur / proses | Kebutuhan pengguna yang dijawab |
|---|---|---|
| Akses & keamanan | login, aktivasi akun, reset password, verifikasi kontak, autentikasi dua langkah | tidak bisa login, akun belum aktif, lupa password/email/HP, validasi OTP |
| Registrasi | NPWP 16 digit, pendaftaran OP/badan, PKP, NITKU/TKU, perubahan data/status, penghapusan NPWP | mendaftar, memperbarui profil, cabang tidak muncul, status WP |
| Otorisasi | PIC/penanggung jawab, role, pihak terkait, delegasi wewenang, impersonate/kuasa | staf tidak melihat menu, memberi/mencabut akses, bertindak atas nama WP |
| TAM | ikhtisar profil, jenis pajak terdaftar, riwayat permohonan, riwayat saldo, fasilitas, billing aktif, buku besar WP | memahami posisi hak/kewajiban dan saldo |
| e-Bupot | bukti potong/pungut, key-in, impor XML, role cabang, koreksi/pembatalan, unduh | membuat, menerima, memperbaiki, mengunduh bukti potong |
| e-Faktur | faktur keluaran/masukan, upload XML, approval, retur, pembatalan/penggantian, dokumen lain | membuat/menerima faktur, faktur tidak muncul, status menunggu |
| SPT Masa | PPh Unifikasi, PPh 21/26, PPN, persiapan, posting, konsep, normal/pembetulan, bayar dan lapor | menyampaikan kewajiban masa |
| SPT Tahunan | OP dan badan, formulir dinamis, prepopulated, lampiran, laporan keuangan, posting, tanda tangan | mengisi dan menyampaikan SPT tahunan |
| Pembayaran | kode billing, daftar tagihan, billing aktif, deposit, pemindahbukuan, penyesuaian pembayaran | membayar kurang bayar/utang, menggunakan deposit |
| Layanan digital | permohonan, tracking, riwayat, unduh produk layanan, tanda tangan elektronik, kelas pajak | mengajukan dan memantau layanan |
| Kasus khusus | PHTB, PBB P5L, VAT refund, deemed VAT, pemungut bea meterai, bendahara pusat, migas, lembaga keuangan | proses WP/jenis transaksi khusus |
| Bantuan & edukasi | Coretaxpedia, buku manual, video, simulator, template XML, kelas pajak, Kring Pajak | belajar dan eskalasi kendala |

Peta ini adalah katalog topik, bukan pernyataan bahwa setiap fitur selalu tersedia untuk semua tipe WP atau role. Akses bergantung pada status, jenis WP, role, jenis pajak terdaftar, dan ketentuan yang berlaku.

## 3. Alur akses dan keamanan akun

### 3.1 Pengguna lama DJP Online
FAQ DJP (diperbarui 14 April 2026) menjelaskan bahwa pengguna DJP Online yang telah memadankan NIK sebagai NPWP dapat memulai akses Coretax dengan membuat kata sandi baru:
1. Buka domain resmi Coretax.
2. Pilih **Lupa Kata Sandi?**
3. Pilih kanal konfirmasi dan masukkan email atau nomor ponsel terdaftar.
4. Isi captcha, setujui pernyataan, lalu kirim.
5. Periksa email/SMS dan pastikan email pengirim berasal dari domain resmi `@pajak.go.id`.
6. Buka tautan resmi dan buat password serta passphrase sesuai ketentuan.
7. Login kembali ke Coretax.

Jika tautan tidak diterima: periksa alamat/nomor yang terdaftar, folder spam, masa berlaku tautan, dan konsistensi identitas. Jangan meminta pengguna mengirim OTP, tautan reset, atau password kepada petugas/AI. Jika email/nomor lama tidak dapat diakses, ikuti prosedur pemulihan identitas resmi dan eskalasi ke KPP/Kring Pajak; jangan membuat akun duplikat.

### 3.2 Pendaftaran WP baru
Alur ringkas yang dipublikasikan DJP:
1. Akses domain resmi dan pilih pendaftaran.
2. Validasi identitas (NIK untuk orang pribadi penduduk).
3. Lengkapi formulir elektronik, profil, alamat/geolokasi, dan data ekonomi sesuai jenis WP.
4. Verifikasi email dan nomor ponsel dengan OTP.
5. Sistem memproses registrasi dan menerbitkan identitas/SKT sesuai hasil validasi.
6. Lakukan aktivasi dan pengaturan password untuk akses pertama.

Siapkan dokumen sesuai tipe WP dan kondisi faktual. Jangan menyimpulkan kewajiban pajak hanya dari keberhasilan registrasi.

### 3.3 NPWP dan NITKU
DJP menerangkan format NPWP 16 digit: NIK untuk orang pribadi penduduk; WP badan, instansi pemerintah, dan orang pribadi nonpenduduk yang telah memiliki NPWP 15 digit menggunakan format 16 digit dengan menambahkan angka 0 di depan NPWP lama. NITKU mengidentifikasi tempat kegiatan usaha. Jangan menganggap NITKU sebagai NPWP baru atau menggunakannya menggantikan NPWP tanpa memeriksa konteks formulir.

### 3.4 PIC, role, pihak terkait dan impersonate
- PIC/penanggung jawab mengelola akses dan tanggung jawab akun WP sesuai kewenangan.
- Role menentukan fungsi/menu yang dapat dijalankan pengguna.
- Pihak terkait dan delegasi harus ditetapkan secara eksplisit dan sesuai kewenangan organisasi.
- Impersonate adalah mekanisme perwakilan untuk menjalankan layanan atas nama WP, bukan berbagi password.
- Jika menu tidak muncul, periksa: identitas WP aktif, role pengguna, relasi pusat/cabang, penunjukan kuasa/PIC, jenis pajak, dan apakah pengguna berada pada konteks WP yang benar.
- Cabut role ketika hubungan kerja/kuasa berakhir. Jangan memberikan role administrator penuh jika tugas hanya memerlukan fungsi terbatas.

Nama menu dan aturan otorisasi dapat berubah. Verifikasi kewenangan hukum (akta/keputusan/penunjukan/kuasa) secara terpisah dari akses teknis.

## 4. Taxpayer Account Management (TAM)

TAM mengonsolidasikan data dari registrasi, SPT, pembayaran, layanan dan proses terkait. Ruang lingkup utamanya:
- **Ikhtisar profil:** identitas, NPWP, alamat/kontak, jenis pajak terdaftar.
- **Riwayat permohonan:** kasus/permohonan yang sedang atau telah diproses.
- **Riwayat saldo/buku besar:** transaksi hak dan kewajiban.
- **Fasilitas:** daftar fasilitas perpajakan yang tercatat aktif.
- **Billing aktif:** kode billing yang belum dibayar dan belum kedaluwarsa.
- **Tracking:** status dan perkembangan permohonan; produk layanan dapat diunduh dari portal jika tersedia.

Interpretasi debit/kredit menurut FAQ TAM DJP:
- Debit mencerminkan kewajiban yang harus dibayar (misalnya SPT kurang bayar, SKPKB/KBT, STP, atau putusan yang menimbulkan kurang bayar).
- Kredit mencerminkan hak/pembayaran WP (misalnya pembayaran, deposit, SPT lebih bayar, SKPLB/SKPPKP/SKPIB atau putusan lebih bayar).

Jangan menyimpulkan saldo akhir hanya dari satu baris. Cocokkan jenis transaksi, masa/tahun pajak, tanggal pembukuan, nomor dokumen, status, dan mutasi buku besar. Bedakan saldo deposit dari pembayaran yang sudah dialokasikan ke kewajiban.

## 5. e-Bupot (bukti pemotongan/pemungutan)

Fungsi utama:
- membuat bukti potong/pungut;
- memasukkan transaksi satu per satu (*key-in*);
- impor massal melalui XML sesuai template/schema;
- menerbitkan bukti potong untuk cabang bila role diberikan WP pusat;
- menggunakan data fasilitas yang terintegrasi jika memenuhi syarat;
- memperbaiki/membatalkan bukti potong sesuai prosedur;
- melihat dan mengunduh bukti potong.

Alur kerja aman:
1. Pastikan WP pemotong, masa pajak, jenis pajak, identitas penerima, NPWP/NIK, NITKU/TKU dan status penerima benar.
2. Cocokkan objek pajak, dasar pengenaan, tarif/fasilitas dan tanggal transaksi dengan dokumen sumber serta peraturan yang berlaku.
3. Pilih key-in atau impor XML. Untuk impor, gunakan template/schema DJP yang sesuai versi; validasi struktur, encoding, field wajib, dan duplikasi sebelum unggah.
4. Periksa hasil validasi dan daftar bukti potong yang terbentuk.
5. Cocokkan total bukti potong dengan payroll/ledger/rekap transaksi.
6. Posting/masukkan data ke SPT Masa terkait, selesaikan pembayaran jika ada, lalu laporkan.
7. Simpan bukti potong dan BPE/nomor tanda terima.

Troubleshooting:
- **Penerima belum ditemukan/NPWP sementara:** verifikasi identitas dan status registrasi; ikuti FAQ spesifik penerima belum terdaftar, jangan mengarang NPWP.
- **NITKU cabang tidak muncul:** cek apakah TKU terdaftar, role pusat-cabang, masa berlaku dan konteks WP.
- **Bupot masuk ke akun pasangan yang salah:** cek status keluarga/NPWP gabung, identitas penerima, dan relasi data; jangan mengubah status keluarga tanpa dasar.
- **Impor XML gagal:** periksa versi template, elemen wajib, format tanggal/angka, encoding, referensi identitas, ukuran file dan pesan validasi.
- **Bukti potong tidak tampil:** cek filter WP/masa/status, role, proses penerbitan, dan apakah data berada pada akun pusat/cabang yang tepat.

## 6. e-Faktur dan dokumen PPN

Fungsi utama:
- pembuatan faktur pajak keluaran secara key-in atau impor XML;
- penerimaan/akses faktur masukan oleh pembeli;
- validasi data transaksi dan identitas pembeli;
- approval/penandatanganan sesuai kewenangan;
- posting faktur ke SPT Masa PPN;
- retur, penggantian, pembatalan dan status menunggu perubahan;
- unduh faktur massal serta dokumen lain keluaran;
- pengelolaan transaksi digunggung dan migrasi transaksi lama sesuai petunjuk.

Alur sebelum membuat faktur:
1. Pastikan profil PKP dan TKU yang digunakan benar.
2. Tentukan jenis transaksi, tanggal, lawan transaksi, identitas pembeli, alamat, barang/jasa, kuantitas, harga, diskon, DPP, PPN/PPnBM, kode transaksi dan fasilitas.
3. Pastikan faktur bukan duplikat dan dokumen pendukung lengkap.
4. Input satu per satu atau unggah XML sesuai template.
5. Periksa hasil validasi dan status persetujuan/penerbitan.
6. Periksa faktur pada daftar keluaran dan konfirmasi faktur masukan dengan pihak pembeli.
7. Posting data faktur ke SPT Masa PPN bila belum otomatis/terposting.
8. Rekonsiliasi daftar faktur dengan SPT, buku penjualan/pembelian dan pembayaran.

Kasus yang sering muncul dalam FAQ DJP:
- faktur masukan tidak ditemukan;
- daftar faktur dan SPT tidak sinkron;
- faktur tanggal mundur;
- uang muka pada sistem lama dan pelunasan di Coretax;
- faktur pengganti/pembatalan dengan status menunggu;
- identitas pembeli dan NITKU;
- faktur kode 07;
- input desimal tiga digit;
- transaksi digunggung;
- retur barang;
- migrasi dan unduh massal.

Untuk faktur tidak muncul, periksa dahulu NPWP/NITKU pembeli, masa/tanggal, status approval, jenis faktur, filter daftar, role dan status pengiriman. Jangan membuat faktur kedua sebelum memastikan faktur pertama benar-benar gagal/ tidak terbentuk.

## 7. SPT Masa

Proses bisnis DJP dibagi menjadi:
1. **Persiapan:** e-Faktur, e-Bupot dan dokumen pendukung.
2. **Penyampaian:** pengisian, validasi, pembayaran dan submit.
3. **Pengolahan:** penelitian/perekaman dan status penerimaan.

### 7.1 SPT Masa PPh Unifikasi / PPh 21/26
- Siapkan data bukti potong/pungut dan pembayaran.
- Data dapat dimasukkan melalui key-in atau XML sesuai modul.
- Periksa masa pajak, identitas, objek, fasilitas, jumlah dasar dan pajak.
- Bagi WP pusat/cabang, pastikan role cabang untuk penerbitan bukti potong.
- Lengkapi SPT, periksa ringkasan dan pembayaran, lalu submit.
- Simpan BPE dan rekonsiliasi dengan ledger.

### 7.2 SPT Masa PPN
- Pastikan faktur keluaran/masukan, dokumen impor/ekspor dan dokumen lain telah benar.
- Periksa posting faktur ke SPT. DJP menjelaskan data faktur dapat menjadi data SPT; jika SPT belum dibuat, data perlu diposting setelah faktur dibuat.
- Periksa pajak keluaran, pajak masukan yang dapat dikreditkan/tidak dapat dikreditkan, kompensasi, pembetulan, dan status lebih/kurang bayar.
- Bayar kurang bayar melalui kode billing atau deposit sesuai pilihan yang tersedia.
- Submit dan simpan BPE.

### 7.3 Normal, pembetulan, konsep dan status
Selalu pastikan jenis SPT (normal/pembetulan), masa/tahun pajak, status konsep, status menunggu pembayaran, status dilaporkan, BPE, dan riwayat SPT. Jangan menghapus konsep atau melakukan posting ulang sebelum memeriksa apakah sudah ada transaksi, pembayaran, atau BPE yang terkait.

## 8. SPT Tahunan Orang Pribadi dan Badan

DJP menyediakan jalur SPT Tahunan OP dan Badan, simulator, video, salindia, formulir, template XML serta konverter Excel ke XML. Buku manual OP menjelaskan formulir dinamis: satu Induk dan lampiran yang muncul berdasarkan jawaban Ya/Tidak dan karakteristik penghasilan.

### 8.1 SPT Tahunan OP
Persiapan umum:
- identitas, status keluarga/tanggungan dan status perpajakan;
- bukti potong/prepopulated;
- penghasilan pekerjaan, usaha, pekerjaan bebas, final, bukan objek dan luar negeri;
- harta, utang, tanggungan;
- laporan pembukuan/pencatatan, peredaran bruto, norma, penyusutan/amortisasi;
- daftar nominatif bila relevan;
- bukti pembayaran zakat/sumbangan wajib bila memenuhi syarat;
- pembayaran/kompensasi lebih bayar.

Jangan menganggap seluruh lampiran selalu muncul. Lampiran bersifat dinamis sesuai jawaban dan kondisi WP. Cocokkan data prepopulated dengan bukti sumber; data yang tampil otomatis tetap perlu diperiksa.

### 8.2 SPT Tahunan Badan
Siapkan laporan keuangan, neraca/laba rugi, rekonsiliasi fiskal, daftar penyusutan/amortisasi, daftar nominatif bila relevan, bukti potong, kredit pajak, pembayaran angsuran, transaksi pihak berelasi dan data pengurus. Gunakan template resmi dan periksa jenis pembukuan/industri. Jangan menyamakan angka laporan komersial dengan fiskal tanpa rekonsiliasi.

### 8.3 Posting, bayar, tanda tangan dan BPE
- Periksa seluruh bagian dan lampiran.
- Jalankan posting bila diminta dan tinjau hasilnya.
- Untuk kurang bayar, pilih pembayaran dengan deposit yang cukup atau billing sesuai opsi sistem; jangan mengasumsikan pembayaran parsial deposit + billing dapat digabung.
- Tanda tangani dengan mekanisme elektronik yang berlaku.
- Pastikan status akhir dilaporkan dan BPE terbit; simpan BPE dan PDF SPT.
- Jika lebih bayar, baca pilihan mekanisme pemeriksaan/pengembalian pendahuluan yang muncul dan periksa syarat hukumnya.

## 9. Pembayaran, kode billing, deposit dan pemindahbukuan

### 9.1 Kode billing
Fitur yang dijelaskan DJP:
- kode billing SPT kurang bayar dapat dihasilkan otomatis saat proses Bayar dan Lapor;
- pembuatan billing dapat mencakup beberapa jenis pajak/masa/ketetapan sesuai fitur;
- daftar tagihan yang belum dibayar membantu memilih utang;
- dashboard billing aktif menampilkan kode yang belum dibayar dan belum kedaluwarsa.

Sebelum membayar, cocokkan NPWP, jenis pajak, KAP/KJS, masa/tahun, jumlah, nomor ketetapan/tagihan dan masa berlaku billing.

### 9.2 Deposit pajak
Deposit adalah saldo pembayaran yang belum dialokasikan ke kewajiban spesifik. FAQ DJP menjelaskan bahwa:
- deposit dapat digunakan untuk pembayaran tagihan melalui pemindahbukuan;
- pada SPT kurang bayar, pilih Bayar dan Lapor lalu opsi deposit jika saldo mencukupi;
- pemindahbukuan dapat otomatis saat submit SPT atau diajukan manual;
- saldo deposit dapat digunakan lintas tahun sesuai FAQ DJP dan mekanisme yang berlaku;
- penggunaan saldo mengikuti FIFO menurut FAQ kode billing deposit.

**Perhatian:** halaman FAQ adalah panduan operasional, bukan pengganti aturan hukum. Periksa tanggal pembaruan FAQ, jenis deposit, saldo buku besar dan ketentuan pembayaran yang berlaku.

### 9.3 Kasus “deposit berkurang, SPT masih konsep”
Jangan langsung menyetor ulang atau membuat pembayaran kedua.
1. Periksa TAM/buku besar: apakah debit/kredit dan mutasi pemindahbukuan tercatat.
2. Periksa Dokumen Saya: apakah bukti pemindahbukuan terbit.
3. Periksa riwayat SPT: konsep, menunggu pembayaran, dilaporkan, pembetulan, atau BPE.
4. Cocokkan nominal, masa, jenis pajak, NPWP dan referensi transaksi.
5. Jika dana sudah terdebit tetapi status SPT tidak berubah, simpan waktu, nomor transaksi, bukti deposit, screenshot yang telah disamarkan, dan ajukan tiket resmi/Kring Pajak/KPP. Jangan mengulang transaksi sampai status pembayaran jelas.

### 9.4 Tanggal pelaporan SPT kurang bayar
FAQ DJP menjelaskan bahwa jika billing dipakai, tanggal lapor terkait tanggal billing dibayar; jika deposit digunakan, tanggal lapor adalah saat Bayar dan Lapor dilakukan. Periksa kembali aturan dan FAQ terbaru untuk masa pajak yang bersangkutan. Jangan mengekstrapolasi aturan satu periode ke periode lain.

## 10. Layanan administrasi digital

Katalog proses layanan meliputi permohonan, perubahan data/status, pengukuhan/pencabutan PKP, NPPN, realisasi investasi, layanan WP, objek PBB P5L, penunjukan/pencabutan pemungut bea meterai, penetapan status/fasilitas tertentu dan layanan spesifik segmen.

Fitur yang dijelaskan DJP:
- akses online melalui Portal Wajib Pajak;
- layanan *borderless* di KPP mana pun untuk kanal offline yang tersedia;
- otomasi untuk layanan dan WP yang memenuhi kriteria;
- unduh mandiri produk layanan;
- tracking status dan riwayat permohonan;
- akses/pendaftaran kelas pajak.

Alur umum:
1. Pilih jenis layanan yang tepat.
2. Baca syarat dan daftar dokumen.
3. Pastikan identitas/role/kuasa dan data WP benar.
4. Isi formulir, unggah dokumen sesuai format/ukuran.
5. Submit dan simpan nomor kasus/permohonan.
6. Pantau status di riwayat/tracking.
7. Unduh produk layanan dan verifikasi tanda tangan elektronik/barcode.
8. Jika ditolak/dikembalikan, baca alasan dan perbaiki data/dokumen sesuai instruksi; jangan mengajukan ulang duplikat tanpa memahami status pertama.

## 11. Pemecahan masalah (runbook)

Gunakan urutan universal: **identifikasi gejala → tentukan modul dan masa pajak → periksa identitas/role → periksa data sumber → baca validasi/status → cek mutasi/riwayat → hindari transaksi duplikat → eskalasi dengan bukti yang disamarkan.**

| Gejala | Pemeriksaan pertama | Tindakan aman |
|---|---|---|
| Login `invalid_grant` | domain, status akun, password, waktu sesi, kanal pemulihan | reset melalui domain resmi; jangan kirim OTP/password |
| OTP/validasi HP gagal | nomor terdaftar, format, akses nomor, data identitas | cek prosedur FAQ khusus; eskalasi jika data kontak lama |
| Lupa email/nomor | apakah kontak masih aktif dan sesuai profil | pemulihan identitas melalui kanal DJP; jangan buat akun baru tanpa instruksi |
| Password/passphrase salah | bedakan password login vs passphrase tanda tangan | gunakan reset/prosedur resmi yang sesuai; jangan menebak berulang |
| Menu/fitur tidak muncul | role, PIC, WP aktif, pusat/cabang, penunjukan kuasa | minta admin WP memperbaiki role resmi |
| NITKU cabang tidak tampil | status TKU, relasi ke NPWP pusat, masa aktif, role | verifikasi registrasi dan hak akses |
| Bupot gagal impor | template/schema, encoding, field wajib, identitas, format tanggal/angka | gunakan template versi resmi, validasi file dan uji batch kecil |
| Faktur masukan tidak ditemukan | NPWP/NITKU pembeli, status faktur, tanggal, filter dan approval | cocokkan dengan penerbit; jangan buat transaksi duplikat |
| Daftar faktur dan SPT berbeda | status posting, masa SPT, filter, perubahan/pembatalan | rekonsiliasi faktur per status dan posting yang belum dilakukan |
| SPT gagal dilaporkan | status konsep, lampiran wajib, validasi, role, tanda tangan, pembayaran | baca pesan error spesifik; simpan konsep dan bukti; jangan menghapus tanpa backup |
| Deposit berkurang tetapi SPT konsep | mutasi buku besar, bukti pemindahbukuan, riwayat SPT | jangan bayar ulang; eskalasi dengan referensi transaksi |
| Billing tidak muncul | status SPT, pilihan Bayar dan Lapor, utang yang dipilih | periksa daftar tagihan/billing aktif dan status SPT |
| SPPB not found | jenis permohonan, dokumen referensi dan status proses | pastikan nomor/jenis dokumen; eskalasi jika referensi resmi valid |
| Incorrect signer passphrase | passphrase sertifikat/tanda tangan, bukan password login | pastikan sertifikat/penandatangan berwenang; jangan bagikan passphrase |
| Error permission 96/99/225 | role/otorisasi, konteks WP, jenis permohonan | catat kode dan waktu; cek FAQ/eskalasi, jangan mengubah role secara sembarang |
| NIK sudah terdaftar | status registrasi/akun lama | gunakan pemulihan/aktivasi akun yang sudah ada, bukan membuat duplikat |
| Total PPN berubah | data faktur/posting dan perubahan transaksi | refresh/review perhitungan dan rekonsiliasi sumber |
| Data pengurus tidak muncul di SPT Badan | data registrasi/pengurus, masa data dan lampiran | perbarui data melalui proses resmi sebelum submit |

Tabel ini adalah triase awal, bukan diagnosis final untuk semua kasus. Untuk kode error yang tidak tercantum atau berubah, cari FAQ DJP terbaru berdasarkan pesan persis.

## 12. Simulator, template, video dan bantuan

- Simulator Coretax/SPT Tahunan memakai data edukasi, bukan data WP sebenarnya. Gunakan untuk latihan, bukan mengirim kewajiban nyata.
- Manual PDF dan template XML/konverter Excel-ke-XML harus dicatat dengan nama, edisi, tanggal dan checksum.
- Video resmi membantu memahami urutan layar, tetapi keputusan pajak tetap harus merujuk peraturan.
- Kanal eskalasi resmi: KPP terdaftar/layanan DJP, Kring Pajak 1500200, dan portal pajak.go.id.
- Untuk tiket, siapkan modul, jenis WP, masa/tahun pajak, waktu kejadian, pesan error lengkap, langkah yang sudah dicoba, nomor referensi (disamarkan bila dibagikan), dan bukti layar yang sudah menutup data sensitif.

## 13. Kebijakan jawaban RAG

1. Jawab dalam bahasa Indonesia sederhana, definisikan istilah UI pada kemunculan pertama.
2. Tanyakan hanya data minimum yang diperlukan: tipe WP (OP/Badan/instansi), modul, masa/tahun pajak, role pengguna, status proses, dan pesan error. Jangan meminta kredensial atau identitas lengkap.
3. Berikan langkah bernomor, prasyarat, hasil yang diharapkan, cara memverifikasi, dan jalur pemulihan.
4. Kutip sumber DJP dengan judul, tanggal pembaruan, URL, dan bagian/heading; jangan mengarang nomor halaman.
5. Bedakan instruksi antarmuka dari kesimpulan hukum. Untuk tarif, tenggat, eligibility, konsekuensi dan sanksi, wajib cek sumber hukum terpisah dan tanggal efektif.
6. Jika sumber manual lebih lama dari FAQ/halaman fitur terbaru, utamakan sumber resmi yang lebih baru untuk UI; tandai konflik versi dan jangan gabungkan langkah yang bertentangan.
7. Jangan memberi jawaban absolut jika role, jenis WP, masa pajak, atau versi aplikasi belum diketahui.
8. Jika bukti resmi tidak cukup, nyatakan tidak cukup dan arahkan ke FAQ/KPP/Kring Pajak.
9. Jangan melakukan submit, bayar, pembatalan, pemindahbukuan, perubahan data atau perubahan role atas nama WP.
10. Jangan menampilkan data pribadi, contoh nomor NPWP/NIK nyata, email, nomor telepon atau rekening dari dokumen sumber.

## 14. Sumber resmi awal

Lihat `source-catalog.json` untuk daftar terstruktur. Sumber jangkar:
- Coretaxpedia: https://www.pajak.go.id/id/coretaxpedia
- Buku panduan: https://www.pajak.go.id/id/coretaxpedia/buku-panduan-coretax-djp
- Kenali Coretax: https://stats.pajak.go.id/id/kenali-coretax
- Registrasi: https://stats.pajak.go.id/id/kenali-coretax/daftar
- SPT Tahunan: https://stats.pajak.go.id/id/kenali-coretax/spt-tahunan
- SPT Masa: https://stats.pajak.go.id/id/kenali-coretax/spt-masa
- TAM: https://stats.pajak.go.id/id/kenali-coretax/taxpayer
- Pembayaran: https://stats.pajak.go.id/id/kenali-coretax/pembayaran
- Layanan: https://stats.pajak.go.id/id/kenali-coretax/layanan-perpajakan
- PMK 81/2024 jo. PMK 1/2026 (legal framework): https://jdih.kemenkeu.go.id/dok/pmk-81-tahun-2024

**Catatan snapshot:** portal Coretaxpedia dan halaman Kenali Coretax menyatakan informasi dapat berubah mengikuti ketentuan dan penyempurnaan sistem. Jadwalkan pemeriksaan sumber berkala; jangan memperlakukan snapshot ini sebagai UI yang tidak berubah.


## 13. FAQ operasional tambahan yang sudah ditautkan ke sumber resmi

Bagian ini memperluas panduan awal dengan topik FAQ individual yang sudah ditemukan dan ditinjau dari cuplikan halaman resmi DJP. Ini belum menggantikan capture halaman lengkap.

### Akses, aktivasi dan keamanan
- Pengguna yang sudah memiliki NPWP tetapi belum memiliki akun DJP Online mengikuti aktivasi akun; alur resmi yang ditinjau mencakup pencarian NPWP, verifikasi foto, detail kontak dan OTP.
- Jika email/nomor telepon lama tidak diketahui, FAQ 16 April 2026 menjelaskan proses permintaan akses digital untuk memperbarui detail kontak. Jangan meminta OTP atau foto identitas melalui AI.
- FAQ pertama kali akses (2 Oktober 2025) menyebut perubahan password untuk pengguna DJP Online, aktivasi bagi pengguna baru, pembuatan kode otorisasi/sertifikat elektronik untuk OP dan verifikasi dua langkah.
- Error `invalid_grant` (2 Oktober 2025) dijelaskan sebagai indikasi proses penerbitan akun/aktivasi yang tidak sempurna. Gunakan prosedur pemulihan resmi dan eskalasi bila berulang; jangan mengulang tindakan sensitif tanpa memeriksa status akun.

### PIC, delegasi dan role
- PIC pusat adalah perwakilan yang ditunjuk dan tercantum sebagai pihak terkait; FAQ menekankan penunjukan harus didukung kewenangan dan bukti tertulis.
- PIC dapat memberikan role drafter/signer sesuai tugas. Gunakan least privilege dan cabut role saat tugas berakhir.
- Error permissions 96/99/225 atau menu hilang dapat terkait role yang belum diberikan. Periksa role yang diperlukan; jangan mengatasi masalah dengan memberikan akses penuh.
- Jika impersonate gagal, periksa relasi pihak terkait/DUK, status akun badan dan penunjukan wakil. Panduan tersebut bertanggal 2025 sehingga perlu dicocokkan dengan UI terbaru.

### Faktur, XML dan SPT
- FAQ DJP menyebut tiga skema pembuatan e-Faktur: key-in, XML massal, dan PJAP terhubung.
- FAQ langkah XML yang diperbarui 27 November 2026 memuat template Excel, sheet Faktur/DetailFaktur, converter, impor, upload dan konfirmasi tanda tangan. Ikuti versi template terbaru dan jangan membulatkan angka secara manual.
- FAQ SPT PPh 21/26 memuat pemilihan periode/tahun, normal/pembetulan, posting, pemeriksaan konsep, Bayar dan Lapor serta tanda tangan.
- FAQ SPT PPN bertanggal 25 September 2025 menyebut draf otomatis tanggal 1 bulan berikutnya. Perlakukan sebagai petunjuk bertanggal, bukan jaminan perilaku sistem terkini.

### TAM dan deposit
- FAQ buku besar menjelaskan debit/kredit kumulatif dan sisa hak/kewajiban. Cocokkan transaksi, tanggal, masa, dokumen dan mutasi.
- FAQ auto-alokasi menyatakan deposit tidak otomatis mengurangi debit tersisa; penggunaan memerlukan pembayaran SPT atau PBK.
- FAQ kode billing deposit (8 Januari 2026) menyatakan masa/tahun mengikuti tanggal sistem, saldo dapat dipakai lintas tahun, dan alokasi FIFO. Periksa kembali panduan yang berlaku untuk tanggal transaksi.

