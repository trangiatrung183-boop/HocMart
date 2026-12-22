-- TÁC DỤNG: Script SQL tham khảo tạo toàn bộ bảng, index, ràng buộc (tương đương app/database.py).
--   Dùng khi muốn tạo DB bằng tay trong SQL Server Management Studio.
-- GỬI ĐẾN / CHUYỂN TIẾP: Không gọi file nào; ứng dụng thực tế tạo bảng qua scripts/init_db.py.
-- LearnSmart: 36 bảng từ ERD + 3 bảng mở rộng ứng dụng.
-- Tạo mới trong database rỗng; init_db.py dùng create_all an toàn khi chạy lại.


CREATE TABLE [AnhSanPham] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[sanPhamId] BIGINT NOT NULL, 
	url NVARCHAR(2048) NOT NULL, 
	[thuTu] INTEGER NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [BienThe] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[sanPhamId] BIGINT NOT NULL, 
	sku VARCHAR(100) NOT NULL, 
	[thuocTinh] NVARCHAR(1000) NOT NULL, 
	gia NUMERIC(19, 2) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (sku), 
	CONSTRAINT [CK_BienThe] CHECK (gia >= 0)
)

;
GO


CREATE TABLE [ChiTietDonHang] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[donId] BIGINT NOT NULL, 
	[bienTheId] BIGINT NOT NULL, 
	[skuSnapshot] VARCHAR(100) NOT NULL, 
	[tenSanPhamSnapshot] NVARCHAR(250) NOT NULL, 
	[thuocTinhSnapshot] NVARCHAR(1000) NOT NULL, 
	[soLuong] INTEGER NOT NULL, 
	[donGiaSnapshot] NUMERIC(19, 2) NOT NULL, 
	[giamGiaPhanBo] NUMERIC(19, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT [CK_ChiTietDonHang] CHECK (soLuong > 0 AND donGiaSnapshot >= 0 AND giamGiaPhanBo >= 0 AND giamGiaPhanBo <= soLuong * donGiaSnapshot)
)

;
GO


CREATE TABLE [ChiTietGioHang] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[gioId] BIGINT NOT NULL, 
	[bienTheId] BIGINT NOT NULL, 
	[soLuong] INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT [CK_ChiTietGioHang] CHECK (soLuong > 0)
)

;
GO


CREATE TABLE [ChiTietPhieuKho] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[phieuId] BIGINT NOT NULL, 
	[bienTheId] BIGINT NOT NULL, 
	[dongDonId] BIGINT NULL, 
	[dongDoiTraId] BIGINT NULL, 
	[soLuongDuKien] INTEGER NULL, 
	[soLuongThucNhan] INTEGER NULL, 
	[soDemKiemKe] INTEGER NULL, 
	[phanLoai] VARCHAR(30) NOT NULL, 
	[bienDongTonThucTe] INTEGER NOT NULL, 
	[bienDongTonGiu] INTEGER NOT NULL, 
	[bienDongTonHong] INTEGER NOT NULL, 
	[bienDongTonCachLy] INTEGER NOT NULL, 
	[tonTruoc] INTEGER NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [ChiTietYeuCauDoiTra] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[yeuCauId] BIGINT NOT NULL, 
	[dongDonId] BIGINT NOT NULL, 
	[soLuong] INTEGER NOT NULL, 
	[soTienDuocHoan] NUMERIC(19, 2) NULL, 
	[hangTot] INTEGER NULL, 
	[hangHong] INTEGER NULL, 
	[hangCachLy] INTEGER NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT [CK_ChiTietYeuCauDoiTra] CHECK (soLuong > 0)
)

;
GO


CREATE TABLE [DanhGia] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[dongDonId] BIGINT NOT NULL, 
	[tacGiaId] BIGINT NOT NULL, 
	[soSao] INTEGER NOT NULL, 
	[noiDung] NTEXT NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[nguoiDuyetId] BIGINT NULL, 
	[duyetLuc] DATETIME2(0) NULL, 
	[lyDoKiemDuyet] NVARCHAR(2000) NULL, 
	[phanHoiCuaHang] NTEXT NULL, 
	[phanHoiLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([dongDonId]), 
	CONSTRAINT [CK_DanhGia] CHECK (soSao BETWEEN 1 AND 5)
)

;
GO


CREATE TABLE [DanhMuc] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	ten NVARCHAR(200) NOT NULL, 
	[moTa] NTEXT NULL, 
	[anhDaiDien] NVARCHAR(2048) NULL, 
	[thuTu] INTEGER NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[minhHoa] VARCHAR(30) NOT NULL DEFAULT '''tools''', 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [DeNghiHoanTien] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maDeNghi] VARCHAR(50) NOT NULL, 
	[donId] BIGINT NOT NULL, 
	[giaoDichThuGocId] BIGINT NOT NULL, 
	[yeuCauHuyId] BIGINT NULL, 
	[yeuCauDoiTraId] BIGINT NULL, 
	[nguoiDuyetId] BIGINT NULL, 
	nguon VARCHAR(30) NOT NULL, 
	[lyDo] NVARCHAR(2000) NOT NULL, 
	[soTien] NUMERIC(19, 2) NOT NULL, 
	[phuongThucHoan] VARCHAR(30) NULL, 
	[thongTinNhanHoan] NVARCHAR(1000) NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[maYeuCauHoan] VARCHAR(128) NOT NULL, 
	[lyDoQuyetDinh] NVARCHAR(2000) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[duyetLuc] DATETIME2(0) NULL, 
	[chungTuHoan] NVARCHAR(2048) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maDeNghi]), 
	UNIQUE ([maYeuCauHoan]), 
	CONSTRAINT [CK_DeNghiHoanTien] CHECK (soTien > 0)
)

;
GO


CREATE TABLE [DiaChi] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[taiKhoanId] BIGINT NOT NULL, 
	[tenNguoiNhan] NVARCHAR(150) NOT NULL, 
	[soDienThoai] VARCHAR(20) NOT NULL, 
	[diaChiDayDu] NVARCHAR(1000) NOT NULL, 
	[macDinh] BIT NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [DonHang] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maDon] VARCHAR(50) NOT NULL, 
	[taiKhoanId] BIGINT NULL, 
	[khuyenMaiId] BIGINT NULL, 
	[khoaChongLap] VARCHAR(128) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[tenNguoiNhan] NVARCHAR(150) NOT NULL, 
	[soDienThoaiNhan] VARCHAR(20) NOT NULL, 
	[diaChiNhan] NVARCHAR(1000) NOT NULL, 
	[ghiChu] NVARCHAR(2000) NULL, 
	[phuongThucThanhToan] VARCHAR(20) NOT NULL, 
	[trangThaiDon] VARCHAR(40) NOT NULL, 
	[trangThaiThanhToan] VARCHAR(40) NOT NULL, 
	[tienHang] NUMERIC(19, 2) NOT NULL, 
	[tienGiam] NUMERIC(19, 2) NOT NULL, 
	[phiGiao] NUMERIC(19, 2) NOT NULL, 
	[tongThanhToan] NUMERIC(19, 2) NOT NULL, 
	[maCodeSnapshot] VARCHAR(50) NULL, 
	[luotKhuyenMaiConTinh] BIT NOT NULL, 
	[hanThanhToan] DATETIME2(0) NULL, 
	[soNgayDoiTraSnapshot] INTEGER NOT NULL, 
	[banGiaoLuc] DATETIME2(0) NULL, 
	[giaoLuc] DATETIME2(0) NULL, 
	[soKien] INTEGER NULL, 
	[trongLuongGram] NUMERIC(12, 3) NULL, 
	[daiCm] NUMERIC(10, 2) NULL, 
	[rongCm] NUMERIC(10, 2) NULL, 
	[caoCm] NUMERIC(10, 2) NULL, 
	[maPhienKhach] VARCHAR(128) NULL, 
	[chuSoHuuKhoa] VARCHAR(128) NOT NULL, 
	[daNhaTon] BIT NOT NULL DEFAULT '0', 
	[trangThaiTruocNgoaiLe] VARCHAR(40) NULL, 
	[lyDoNgoaiLe] NVARCHAR(2000) NULL, 
	[capNhatLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maDon]), 
	UNIQUE ([khoaChongLap]), 
	CONSTRAINT [CK_DonHang] CHECK (tienHang >= 0 AND tienGiam >= 0 AND tienGiam <= tienHang AND phiGiao >= 0 AND tongThanhToan = tienHang - tienGiam + phiGiao)
)

;
GO


CREATE TABLE [DonViVanChuyen] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	ma VARCHAR(50) NOT NULL, 
	ten NVARCHAR(200) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (ma)
)

;
GO


CREATE TABLE [GiaoDichThanhToan] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[donId] BIGINT NOT NULL, 
	[giaoDichGocId] BIGINT NULL, 
	[deNghiHoanId] BIGINT NULL, 
	[nguoiGhiNhanId] BIGINT NULL, 
	loai VARCHAR(30) NOT NULL, 
	[maThamChieu] VARCHAR(128) NOT NULL, 
	[maDoiTac] VARCHAR(128) NULL, 
	[maChungTuThuCong] VARCHAR(128) NULL, 
	[khoaChongLap] VARCHAR(128) NOT NULL, 
	[soTien] NUMERIC(19, 2) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[hoanTatLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maThamChieu]), 
	UNIQUE ([khoaChongLap]), 
	CONSTRAINT [CK_GiaoDichThanhToan] CHECK (soTien > 0 AND ((loai = 'REFUND' AND giaoDichGocId IS NOT NULL AND deNghiHoanId IS NOT NULL) OR (loai <> 'REFUND' AND giaoDichGocId IS NULL AND deNghiHoanId IS NULL)))
)

;
GO


CREATE TABLE [GioHang] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[taiKhoanId] BIGINT NULL, 
	[maPhienKhach] VARCHAR(128) NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT [CK_GioHang] CHECK ((taiKhoanId IS NULL AND maPhienKhach IS NOT NULL) OR (taiKhoanId IS NOT NULL AND maPhienKhach IS NULL))
)

;
GO


CREATE TABLE [GioiHanTruyCap] (
	ma VARCHAR(150) NOT NULL, 
	[soLan] INTEGER NOT NULL, 
	[hetHan] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (ma)
)

;
GO


CREATE TABLE [KhuyenMai] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maCode] VARCHAR(50) NOT NULL, 
	[loaiGiam] VARCHAR(20) NOT NULL, 
	[giaTriGiam] NUMERIC(19, 2) NOT NULL, 
	[mucGiamToiDa] NUMERIC(19, 2) NULL, 
	[giaTriDonToiThieu] NUMERIC(19, 2) NOT NULL, 
	[batDau] DATETIME2(0) NOT NULL, 
	[ketThuc] DATETIME2(0) NOT NULL, 
	[gioiHanTong] INTEGER NULL, 
	[gioiHanMoiTaiKhoan] INTEGER NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maCode]), 
	CONSTRAINT [CK_KhuyenMai] CHECK (ketThuc > batDau AND giaTriGiam >= 0 AND (loaiGiam <> 'PERCENT' OR giaTriGiam <= 100))
)

;
GO


CREATE TABLE [LichSuDonHang] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[donId] BIGINT NOT NULL, 
	[nguoiThaoTacId] BIGINT NULL, 
	[trangThaiCu] VARCHAR(40) NULL, 
	[trangThaiMoi] VARCHAR(40) NOT NULL, 
	[noiDung] NVARCHAR(2000) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [LichSuVanChuyen] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[vanDonId] BIGINT NOT NULL, 
	[maSuKien] VARCHAR(128) NOT NULL, 
	[trangThaiHang] NVARCHAR(100) NOT NULL, 
	[trangThaiChuan] VARCHAR(40) NOT NULL, 
	[suKienLuc] DATETIME2(0) NOT NULL, 
	[nhanLuc] DATETIME2(0) NOT NULL, 
	[noiDung] NVARCHAR(2000) NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [LichSuYeuCauDoiTra] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[yeuCauId] BIGINT NOT NULL, 
	[nguoiThaoTacId] BIGINT NULL, 
	[trangThaiCu] VARCHAR(30) NULL, 
	[trangThaiMoi] VARCHAR(30) NOT NULL, 
	[noiDung] NVARCHAR(2000) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [MaXacThuc] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[taiKhoanId] BIGINT NULL, 
	[soDienThoaiDich] VARCHAR(20) NOT NULL, 
	[mucDich] VARCHAR(30) NOT NULL, 
	[otpHash] VARCHAR(255) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[hetHanLuc] DATETIME2(0) NOT NULL, 
	[soLanSai] INTEGER NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT [CK_MaXacThuc] CHECK (hetHanLuc > taoLuc AND soLanSai >= 0)
)

;
GO


CREATE TABLE [NhatKyHeThong] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[nguoiThaoTacId] BIGINT NULL, 
	[hanhDong] VARCHAR(100) NOT NULL, 
	[loaiDoiTuong] VARCHAR(100) NOT NULL, 
	[maDoiTuong] VARCHAR(128) NULL, 
	[noiDung] NTEXT NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [PhienDangNhap] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[taiKhoanId] BIGINT NOT NULL, 
	[tokenHash] VARCHAR(255) NOT NULL, 
	[vaiTroTaiLucCap] NVARCHAR(500) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[hetHanLuc] DATETIME2(0) NOT NULL, 
	[thuHoiLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([tokenHash]), 
	CONSTRAINT [CK_PhienDangNhap] CHECK (hetHanLuc > taoLuc)
)

;
GO


CREATE TABLE [PhieuKho] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maPhieu] VARCHAR(50) NOT NULL, 
	loai VARCHAR(30) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[donId] BIGINT NULL, 
	[yeuCauDoiTraId] BIGINT NULL, 
	[nguoiLapId] BIGINT NOT NULL, 
	[nguoiDuyetId] BIGINT NULL, 
	[lyDo] NVARCHAR(2000) NULL, 
	[chungTu] NVARCHAR(2048) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[duyetLuc] DATETIME2(0) NULL, 
	[hoanTatLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maPhieu])
)

;
GO


CREATE TABLE [SanPham] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[danhMucId] BIGINT NOT NULL, 
	ten NVARCHAR(250) NOT NULL, 
	[moTa] NTEXT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[noiBat] BIT NOT NULL DEFAULT '0', 
	[minhHoa] VARCHAR(30) NOT NULL DEFAULT '''notebook''', 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [TaiKhoan] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[hoTen] NVARCHAR(150) NOT NULL, 
	[soDienThoai] VARCHAR(20) NOT NULL, 
	email NVARCHAR(254) NULL, 
	[matKhauHash] VARCHAR(255) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[soLanSai] INTEGER NOT NULL, 
	[khoaDen] DATETIME2(0) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[maKhoiPhucHash] VARCHAR(64) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([soDienThoai]), 
	CONSTRAINT [CK_TaiKhoan] CHECK (soLanSai >= 0)
)

;
GO


CREATE TABLE [TaiKhoanVaiTro] (
	[taiKhoanId] BIGINT NOT NULL, 
	[vaiTroMa] VARCHAR(30) NOT NULL, 
	PRIMARY KEY ([taiKhoanId], [vaiTroMa])
)

;
GO


CREATE TABLE [TepDanhGia] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[danhGiaId] BIGINT NOT NULL, 
	url NVARCHAR(2048) NOT NULL, 
	[loaiTep] VARCHAR(100) NOT NULL, 
	[dungLuongByte] BIGINT NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [TepYeuCauDoiTra] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[yeuCauId] BIGINT NOT NULL, 
	url NVARCHAR(2048) NOT NULL, 
	[loaiTep] VARCHAR(100) NOT NULL, 
	[dungLuongByte] BIGINT NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [ThamSoCauHinh] (
	ma VARCHAR(100) NOT NULL, 
	[giaTri] NVARCHAR(1000) NOT NULL, 
	[kieuDuLieu] VARCHAR(30) NOT NULL, 
	[capNhatBoiId] BIGINT NOT NULL, 
	[capNhatLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (ma)
)

;
GO


CREATE TABLE [ThongBao] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[taiKhoanNhanId] BIGINT NULL, 
	[vaiTroNhanMa] VARCHAR(30) NULL, 
	kenh VARCHAR(30) NOT NULL, 
	[dichNhan] NVARCHAR(300) NULL, 
	[noiDung] NTEXT NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [TinNhanHoTro] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[yeuCauId] BIGINT NOT NULL, 
	[nguoiGuiId] BIGINT NULL, 
	[loaiNguoiGui] VARCHAR(20) NOT NULL, 
	[noiDung] NTEXT NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[tenNguoiGui] NVARCHAR(150) NOT NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [TonKho] (
	[bienTheId] BIGINT NOT NULL, 
	[tonThucTe] INTEGER NOT NULL, 
	[tonDaGiu] INTEGER NOT NULL, 
	[tonHong] INTEGER NOT NULL, 
	[tonCachLy] INTEGER NOT NULL, 
	PRIMARY KEY ([bienTheId]), 
	CONSTRAINT [CK_TonKho] CHECK (tonThucTe >= 0 AND tonDaGiu >= 0 AND tonHong >= 0 AND tonCachLy >= 0 AND tonDaGiu <= tonThucTe)
)

;
GO


CREATE TABLE [VaiTro] (
	ma VARCHAR(30) NOT NULL, 
	ten NVARCHAR(100) NOT NULL, 
	PRIMARY KEY (ma)
)

;
GO


CREATE TABLE [YeuCauDoiTra] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maYeuCau] VARCHAR(50) NOT NULL, 
	[donId] BIGINT NOT NULL, 
	[lyDo] NVARCHAR(2000) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[nguoiDuyetId] BIGINT NULL, 
	[lyDoQuyetDinh] NVARCHAR(2000) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[duyetLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maYeuCau])
)

;
GO


CREATE TABLE [YeuCauHuy] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[donId] BIGINT NOT NULL, 
	[lyDo] NVARCHAR(2000) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[nguoiDuyetId] BIGINT NULL, 
	[lyDoQuyetDinh] NVARCHAR(2000) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[duyetLuc] DATETIME2(0) NULL, 
	[khoXacNhanDungLuc] DATETIME2(0) NULL, 
	PRIMARY KEY (id)
)

;
GO


CREATE TABLE [TepTaiLen] (
	id VARCHAR(50) NOT NULL, 
	[chuPhien] VARCHAR(128) NOT NULL, 
	[taiKhoanId] BIGINT NULL, 
	[loaiTep] VARCHAR(100) NOT NULL, 
	[dungLuong] INTEGER NOT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id)
)

;
GO


CREATE TABLE [VanDon] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[donId] BIGINT NOT NULL, 
	[donViVanChuyenId] BIGINT NOT NULL, 
	[trackingNumber] VARCHAR(100) NOT NULL, 
	[trangThai] VARCHAR(40) NOT NULL, 
	[tienCOD] NUMERIC(19, 2) NOT NULL, 
	[phiGiaoHang] NUMERIC(19, 2) NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[dongBoGanNhatLuc] DATETIME2(0) NULL, 
	[mocSuKienHienTaiLuc] DATETIME2(0) NULL, 
	[nguoiGiaoId] BIGINT NULL, 
	[tienChuyenCOD] NUMERIC(18, 0) NULL, 
	[maKeCOD] VARCHAR(64) NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([donId]), 
	CONSTRAINT [FK_VanDon_NguoiGiao] FOREIGN KEY([nguoiGiaoId]) REFERENCES [TaiKhoan] (id)
)

;
GO


CREATE TABLE [YeuCauHoTro] (
	id BIGINT NOT NULL IDENTITY(1,1), 
	[maYeuCau] VARCHAR(50) NOT NULL, 
	[donId] BIGINT NULL, 
	[chuDe] NVARCHAR(200) NOT NULL, 
	[phanLoai] NVARCHAR(100) NULL, 
	[thongTinLienHe] NVARCHAR(300) NOT NULL, 
	[trangThai] VARCHAR(30) NOT NULL, 
	[nguoiXuLyId] BIGINT NULL, 
	[taoLuc] DATETIME2(0) NOT NULL, 
	[capNhatLuc] DATETIME2(0) NOT NULL, 
	[taiKhoanId] BIGINT NULL, 
	[maPhienKhach] VARCHAR(128) NULL, 
	[tenKhach] NVARCHAR(150) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE ([maYeuCau]), 
	FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id)
)

;
GO


CREATE TABLE [YeuThich] (
	[taiKhoanId] BIGINT NOT NULL, 
	[sanPhamId] BIGINT NOT NULL, 
	PRIMARY KEY ([taiKhoanId], [sanPhamId]), 
	FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id), 
	FOREIGN KEY([sanPhamId]) REFERENCES [SanPham] (id)
)

;
GO

ALTER TABLE [TaiKhoanVaiTro] ADD CONSTRAINT [FK_TaiKhoanVaiTro_vaiTroMa] FOREIGN KEY([vaiTroMa]) REFERENCES [VaiTro] (ma);
GO

ALTER TABLE [TaiKhoanVaiTro] ADD CONSTRAINT [FK_TaiKhoanVaiTro_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [PhienDangNhap] ADD CONSTRAINT [FK_PhienDangNhap_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [MaXacThuc] ADD CONSTRAINT [FK_MaXacThuc_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [DiaChi] ADD CONSTRAINT [FK_DiaChi_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

CREATE UNIQUE INDEX [UX_DiaChi_MacDinh] ON [DiaChi] ([taiKhoanId]) WHERE macDinh = 1;
GO

ALTER TABLE [ThamSoCauHinh] ADD CONSTRAINT [FK_ThamSoCauHinh_capNhatBoiId] FOREIGN KEY([capNhatBoiId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [ThongBao] ADD CONSTRAINT [FK_ThongBao_taiKhoanNhanId] FOREIGN KEY([taiKhoanNhanId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [ThongBao] ADD CONSTRAINT [FK_ThongBao_vaiTroNhanMa] FOREIGN KEY([vaiTroNhanMa]) REFERENCES [VaiTro] (ma);
GO

ALTER TABLE [NhatKyHeThong] ADD CONSTRAINT [FK_NhatKyHeThong_nguoiThaoTacId] FOREIGN KEY([nguoiThaoTacId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [SanPham] ADD CONSTRAINT [FK_SanPham_danhMucId] FOREIGN KEY([danhMucId]) REFERENCES [DanhMuc] (id);
GO

CREATE INDEX [IX_SanPham_danhMucId] ON [SanPham] ([danhMucId]);
GO

ALTER TABLE [AnhSanPham] ADD CONSTRAINT [FK_AnhSanPham_sanPhamId] FOREIGN KEY([sanPhamId]) REFERENCES [SanPham] (id);
GO

ALTER TABLE [BienThe] ADD CONSTRAINT [FK_BienThe_sanPhamId] FOREIGN KEY([sanPhamId]) REFERENCES [SanPham] (id);
GO

CREATE INDEX [IX_BienThe_sanPhamId] ON [BienThe] ([sanPhamId]);
GO

ALTER TABLE [TonKho] ADD CONSTRAINT [FK_TonKho_bienTheId] FOREIGN KEY([bienTheId]) REFERENCES [BienThe] (id);
GO

ALTER TABLE [GioHang] ADD CONSTRAINT [FK_GioHang_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

CREATE UNIQUE INDEX [UX_GioHang_TaiKhoan] ON [GioHang] ([taiKhoanId]) WHERE taiKhoanId IS NOT NULL;
GO

CREATE UNIQUE INDEX [UX_GioHang_Khach] ON [GioHang] ([maPhienKhach]) WHERE maPhienKhach IS NOT NULL;
GO

ALTER TABLE [ChiTietGioHang] ADD CONSTRAINT [FK_ChiTietGioHang_bienTheId] FOREIGN KEY([bienTheId]) REFERENCES [BienThe] (id);
GO

ALTER TABLE [ChiTietGioHang] ADD CONSTRAINT [FK_ChiTietGioHang_gioId] FOREIGN KEY([gioId]) REFERENCES [GioHang] (id);
GO

CREATE UNIQUE INDEX [UX_ChiTietGio] ON [ChiTietGioHang] ([gioId], [bienTheId]);
GO

ALTER TABLE [DonHang] ADD CONSTRAINT [FK_DonHang_khuyenMaiId] FOREIGN KEY([khuyenMaiId]) REFERENCES [KhuyenMai] (id);
GO

ALTER TABLE [DonHang] ADD CONSTRAINT [FK_DonHang_taiKhoanId] FOREIGN KEY([taiKhoanId]) REFERENCES [TaiKhoan] (id);
GO

CREATE INDEX [IX_DonHang_taiKhoanId] ON [DonHang] ([taiKhoanId]);
GO

ALTER TABLE [ChiTietDonHang] ADD CONSTRAINT [FK_ChiTietDonHang_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

ALTER TABLE [ChiTietDonHang] ADD CONSTRAINT [FK_ChiTietDonHang_bienTheId] FOREIGN KEY([bienTheId]) REFERENCES [BienThe] (id);
GO

CREATE INDEX [IX_ChiTietDonHang_donId] ON [ChiTietDonHang] ([donId]);
GO

CREATE UNIQUE INDEX [UX_DongDon] ON [ChiTietDonHang] ([donId], [bienTheId]);
GO

ALTER TABLE [LichSuDonHang] ADD CONSTRAINT [FK_LichSuDonHang_nguoiThaoTacId] FOREIGN KEY([nguoiThaoTacId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [LichSuDonHang] ADD CONSTRAINT [FK_LichSuDonHang_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

CREATE INDEX [IX_LichSuDonHang_donId] ON [LichSuDonHang] ([donId]);
GO

ALTER TABLE [GiaoDichThanhToan] ADD CONSTRAINT [FK_GiaoDichThanhToan_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

ALTER TABLE [GiaoDichThanhToan] ADD CONSTRAINT [FK_GiaoDichThanhToan_nguoiGhiNhanId] FOREIGN KEY([nguoiGhiNhanId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [GiaoDichThanhToan] ADD CONSTRAINT [FK_GiaoDichThanhToan_deNghiHoanId] FOREIGN KEY([deNghiHoanId]) REFERENCES [DeNghiHoanTien] (id);
GO

ALTER TABLE [GiaoDichThanhToan] ADD CONSTRAINT [FK_GiaoDichThanhToan_giaoDichGocId] FOREIGN KEY([giaoDichGocId]) REFERENCES [GiaoDichThanhToan] (id);
GO

CREATE UNIQUE INDEX [UX_Hoan_ChungTu] ON [GiaoDichThanhToan] ([maChungTuThuCong]) WHERE maChungTuThuCong IS NOT NULL;
GO

CREATE UNIQUE INDEX [UX_Hoan_DeNghi] ON [GiaoDichThanhToan] ([deNghiHoanId]) WHERE deNghiHoanId IS NOT NULL;
GO

CREATE UNIQUE INDEX [UX_COD_ThuMotLan] ON [GiaoDichThanhToan] ([donId]) WHERE loai = 'COD_COLLECTION' AND trangThai = 'SUCCESS';
GO

ALTER TABLE [DeNghiHoanTien] ADD CONSTRAINT [FK_DeNghiHoanTien_nguoiDuyetId] FOREIGN KEY([nguoiDuyetId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [DeNghiHoanTien] ADD CONSTRAINT [FK_DeNghiHoanTien_yeuCauHuyId] FOREIGN KEY([yeuCauHuyId]) REFERENCES [YeuCauHuy] (id);
GO

ALTER TABLE [DeNghiHoanTien] ADD CONSTRAINT [FK_DeNghiHoanTien_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

ALTER TABLE [DeNghiHoanTien] ADD CONSTRAINT [FK_DeNghiHoanTien_yeuCauDoiTraId] FOREIGN KEY([yeuCauDoiTraId]) REFERENCES [YeuCauDoiTra] (id);
GO

ALTER TABLE [DeNghiHoanTien] ADD CONSTRAINT [FK_DeNghiHoanTien_giaoDichThuGocId] FOREIGN KEY([giaoDichThuGocId]) REFERENCES [GiaoDichThanhToan] (id);
GO

ALTER TABLE [YeuCauHuy] ADD CONSTRAINT [FK_YeuCauHuy_nguoiDuyetId] FOREIGN KEY([nguoiDuyetId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [YeuCauHuy] ADD CONSTRAINT [FK_YeuCauHuy_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

CREATE UNIQUE INDEX [UX_Huy_ChoDuyet] ON [YeuCauHuy] ([donId]) WHERE trangThai = 'REQUESTED';
GO

ALTER TABLE [YeuCauDoiTra] ADD CONSTRAINT [FK_YeuCauDoiTra_nguoiDuyetId] FOREIGN KEY([nguoiDuyetId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [YeuCauDoiTra] ADD CONSTRAINT [FK_YeuCauDoiTra_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

CREATE INDEX [IX_YeuCauDoiTra_donId] ON [YeuCauDoiTra] ([donId]);
GO

ALTER TABLE [ChiTietYeuCauDoiTra] ADD CONSTRAINT [FK_ChiTietYeuCauDoiTra_dongDonId] FOREIGN KEY([dongDonId]) REFERENCES [ChiTietDonHang] (id);
GO

ALTER TABLE [ChiTietYeuCauDoiTra] ADD CONSTRAINT [FK_ChiTietYeuCauDoiTra_yeuCauId] FOREIGN KEY([yeuCauId]) REFERENCES [YeuCauDoiTra] (id);
GO

CREATE UNIQUE INDEX [UX_DongTra] ON [ChiTietYeuCauDoiTra] ([yeuCauId], [dongDonId]);
GO

ALTER TABLE [LichSuYeuCauDoiTra] ADD CONSTRAINT [FK_LichSuYeuCauDoiTra_nguoiThaoTacId] FOREIGN KEY([nguoiThaoTacId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [LichSuYeuCauDoiTra] ADD CONSTRAINT [FK_LichSuYeuCauDoiTra_yeuCauId] FOREIGN KEY([yeuCauId]) REFERENCES [YeuCauDoiTra] (id);
GO

ALTER TABLE [TepYeuCauDoiTra] ADD CONSTRAINT [FK_TepYeuCauDoiTra_yeuCauId] FOREIGN KEY([yeuCauId]) REFERENCES [YeuCauDoiTra] (id);
GO

ALTER TABLE [DanhGia] ADD CONSTRAINT [FK_DanhGia_nguoiDuyetId] FOREIGN KEY([nguoiDuyetId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [DanhGia] ADD CONSTRAINT [FK_DanhGia_tacGiaId] FOREIGN KEY([tacGiaId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [DanhGia] ADD CONSTRAINT [FK_DanhGia_dongDonId] FOREIGN KEY([dongDonId]) REFERENCES [ChiTietDonHang] (id);
GO

ALTER TABLE [TepDanhGia] ADD CONSTRAINT [FK_TepDanhGia_danhGiaId] FOREIGN KEY([danhGiaId]) REFERENCES [DanhGia] (id);
GO

ALTER TABLE [YeuCauHoTro] ADD CONSTRAINT [FK_YeuCauHoTro_nguoiXuLyId] FOREIGN KEY([nguoiXuLyId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [YeuCauHoTro] ADD CONSTRAINT [FK_YeuCauHoTro_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

ALTER TABLE [TinNhanHoTro] ADD CONSTRAINT [FK_TinNhanHoTro_nguoiGuiId] FOREIGN KEY([nguoiGuiId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [TinNhanHoTro] ADD CONSTRAINT [FK_TinNhanHoTro_yeuCauId] FOREIGN KEY([yeuCauId]) REFERENCES [YeuCauHoTro] (id);
GO

CREATE INDEX [IX_TinNhanHoTro_yeuCauId] ON [TinNhanHoTro] ([yeuCauId]);
GO

ALTER TABLE [PhieuKho] ADD CONSTRAINT [FK_PhieuKho_nguoiDuyetId] FOREIGN KEY([nguoiDuyetId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [PhieuKho] ADD CONSTRAINT [FK_PhieuKho_nguoiLapId] FOREIGN KEY([nguoiLapId]) REFERENCES [TaiKhoan] (id);
GO

ALTER TABLE [PhieuKho] ADD CONSTRAINT [FK_PhieuKho_yeuCauDoiTraId] FOREIGN KEY([yeuCauDoiTraId]) REFERENCES [YeuCauDoiTra] (id);
GO

ALTER TABLE [PhieuKho] ADD CONSTRAINT [FK_PhieuKho_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

CREATE UNIQUE INDEX [UX_Xuat_MotLan] ON [PhieuKho] ([donId]) WHERE loai = 'XUAT';
GO

ALTER TABLE [ChiTietPhieuKho] ADD CONSTRAINT [FK_ChiTietPhieuKho_phieuId] FOREIGN KEY([phieuId]) REFERENCES [PhieuKho] (id);
GO

ALTER TABLE [ChiTietPhieuKho] ADD CONSTRAINT [FK_ChiTietPhieuKho_dongDoiTraId] FOREIGN KEY([dongDoiTraId]) REFERENCES [ChiTietYeuCauDoiTra] (id);
GO

ALTER TABLE [ChiTietPhieuKho] ADD CONSTRAINT [FK_ChiTietPhieuKho_dongDonId] FOREIGN KEY([dongDonId]) REFERENCES [ChiTietDonHang] (id);
GO

ALTER TABLE [ChiTietPhieuKho] ADD CONSTRAINT [FK_ChiTietPhieuKho_bienTheId] FOREIGN KEY([bienTheId]) REFERENCES [BienThe] (id);
GO

ALTER TABLE [VanDon] ADD CONSTRAINT [FK_VanDon_donId] FOREIGN KEY([donId]) REFERENCES [DonHang] (id);
GO

ALTER TABLE [VanDon] ADD CONSTRAINT [FK_VanDon_donViVanChuyenId] FOREIGN KEY([donViVanChuyenId]) REFERENCES [DonViVanChuyen] (id);
GO

CREATE UNIQUE INDEX [UX_VanDon_MaKeCOD] ON [VanDon] ([maKeCOD]) WHERE maKeCOD IS NOT NULL;
GO

CREATE UNIQUE INDEX [UX_VanDon_Tracking] ON [VanDon] ([donViVanChuyenId], [trackingNumber]);
GO

ALTER TABLE [LichSuVanChuyen] ADD CONSTRAINT [FK_LichSuVanChuyen_vanDonId] FOREIGN KEY([vanDonId]) REFERENCES [VanDon] (id);
GO

CREATE UNIQUE INDEX [UX_VanDon_Event] ON [LichSuVanChuyen] ([vanDonId], [maSuKien]);
GO