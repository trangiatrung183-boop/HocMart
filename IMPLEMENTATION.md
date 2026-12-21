# Đối chiếu triển khai FastAPI

## Công nghệ

Python/FastAPI, SQLAlchemy Core + pyodbc, SQL Server. Frontend HTML/CSS/JavaScript thuần. Chạy chung origin bằng Uvicorn, HTML gọi API qua `fetch`, điều hướng hash. Không có React, TypeScript, Node backend, Cloudflare Workers hoặc D1 trong bản này.

## Bảng dữ liệu

36 bảng gốc được trích từ tài liệu `Dac-ta-lop-va-thiet-ke-CSDL.docx`, gồm tổng cộng 290 cột, có IDENTITY BIGINT cho ID tự tăng, NVARCHAR cho tiếng Việt, DECIMAL cho tiền và DATETIME2 cho thời gian. Khóa ngoại dùng NO ACTION, tránh mất lịch sử khi xóa dữ liệu. Các nghiệp vụ quản lý chủ yếu dùng trạng thái ẩn/khóa thay vì xóa bản ghi có tham chiếu.

Các mở rộng được khai báo trực tiếp sau phần schema gốc trong `app/database.py`:

| Bảng | Cột/mục đích bổ sung |
|---|---|
| TaiKhoan | maKhoiPhucHash: khôi phục không SMS |
| SanPham | noiBat, minhHoa: trình bày trang chủ và SVG mẫu |
| DanhMuc | minhHoa: SVG mẫu khi chưa có ảnh |
| DonHang | maPhienKhach, chuSoHuuKhoa, daNhaTon, trạng thái/lý do ngoại lệ, capNhatLuc |
| YeuCauHoTro | taiKhoanId, maPhienKhach, tenKhach: sở hữu phiếu hỗ trợ |
| TinNhanHoTro | tenNguoiGui: tên hiển thị snapshot |
| ChiTietYeuCauDoiTra | hangTot, hangHong, hangCachLy: kiểm nhận thực tế |
| ChiTietPhieuKho | tonTruoc: kiểm kê không ghi đè khi tồn đã thay đổi |
| DeNghiHoanTien | chungTuHoan: danh sách đường dẫn ảnh chứng từ |
| VanDon | nguoiGiaoId liên kết tài khoản được phân công. tienChuyenCOD và maKeCOD lưu số tiền thực chuyển và tham chiếu bảng kê. |
| YeuThich (mới) | Liên kết tài khoản–sản phẩm |
| TepTaiLen (mới) | Metadata, sở hữu, kích thước, loại ảnh |
| GioiHanTruyCap (mới) | Giới hạn đăng nhập, khôi phục, tra cứu và upload |

Nội dung tin nhắn hỗ trợ lưu text và đường dẫn ảnh dưới dạng JSON trong cột nội dung; các quan hệ tài khoản/phiếu/tin nhắn vẫn dùng PK/FK. Chứng từ hoàn tiền chỉ lưu danh sách URL JSON trong cột riêng, không thay bảng giao dịch hoặc quan hệ thu/hoàn.

## Use case

| UC | Vị trí/hiện thực |
|---|---|
| 01–03 | Đăng ký, đăng nhập, tạm khóa, phiên, khôi phục bằng mã ngẫu nhiên thay SMS, đổi mật khẩu |
| 04–05 | Danh mục, tìm/lọc/sắp xếp, ảnh/biến thể/đánh giá, giỏ theo chủ/phiên và gộp giỏ |
| 06 | Chốt giá/phí/coupon/địa chỉ, giữ tồn toàn đơn trong transaction và chống tạo trùng |
| 07 | Hoãn online theo yêu cầu; lựa chọn bị vô hiệu hóa, API chặn ONLINE |
| 08–10 | Tra cứu bằng mã+điện thoại hoặc tài khoản, timeline, hủy phối hợp kho, trả từng phần theo hạn snapshot |
| 11–14 | Phiếu hỗ trợ và hội thoại, hồ sơ/địa chỉ mặc định, lịch sử đơn tìm kiếm/phân trang, đánh giá đã mua/chờ duyệt |
| 15–19 | Sản phẩm/SKU/ảnh, danh mục, khuyến mãi, tài khoản/quyền, cấu hình cửa hàng |
| 20–23 | Xác nhận/ngoại lệ, duyệt hủy/trả, phản hồi đánh giá, phân công/phân loại/đóng/mở lại hỗ trợ |
| 24–27 | Nhập/kiểm kê có duyệt, lấy/đóng gói đối chiếu đủ SKU, bàn giao trừ kho, người giao cập nhật vận đơn được phân công, giao lại hoặc chuyển hoàn, kiểm nhận hàng trả |
| 28–30 | Danh sách COD chờ đối soát, bảng kê điện tử của người giao và nhập CSV, đề nghị/từ chối/ghi hoàn thủ công, báo cáo vận hành và tài chính tách quyền |

## Quy tắc bảo toàn

- Giỏ chưa giữ tồn; checkout giữ tồn. Phiếu xuất và vận đơn mỗi đơn là duy nhất theo chỉ mục SQL.
- Khóa transaction bằng `sp_getapplock` nằm trong SQL Server, dùng được với nhiều tiến trình API. Ngoại lệ rollback toàn transaction; không lưu đơn hoặc kho dở dang.
- Các khóa đơn/coupon/điện thoại/SKU/tham chiếu thu/hoàn kiểm tra trong dịch vụ và được UNIQUE hỗ trợ.
- Tồn không âm và lượng giữ không vượt tồn thực tế có CHECK độc lập tại database.
- Tổng tiền đơn có CHECK bằng tiền hàng trừ giảm cộng phí. Hoàn phải liên kết khoản thu gốc và đề nghị.
- Phân quyền backend trên từng thao tác; dữ liệu trả về được lọc theo vai trò/chủ sở hữu. Admin không làm kế toán, không gỡ quản trị hoạt động cuối.
- Hash mật khẩu PBKDF2 SHA-256, 600.000 vòng; token/khôi phục dùng secrets và chỉ lưu SHA-256. Cookie HttpOnly + SameSite=Strict; HTTPS thì Secure. POST yêu cầu Origin cùng origin.
- Tệp ảnh 3 MB, PNG/JPG/WEBP kiểm tra chữ ký đầu tệp, URL ngẫu nhiên và có metadata sở hữu. Chỉ cho đính kèm tệp phiên/tài khoản sở hữu. Không có dịch vụ quét tệp bên ngoài.
- Đơn giữ snapshot SKU/tên/thuộc tính/giá/giảm/địa chỉ/hạn trả. Trả một phần phân bổ làm tròn cộng dồn để tổng số hoàn đúng giá trị hàng.

## Chạy thử và giới hạn

Đã chạy kiểm thử tích hợp với SQL Server 17 tại localhost. Các kiểm thử tạo database riêng tên `HocMartFastAPI_Test_*` và không tự xóa. SQLAlchemy 2.0.48 phát thông báo chưa nhận diện version 17 nhưng các truy vấn, FK, CHECK, transaction và kiểm thử đã thành công.

Các màn hình quản lý dùng tìm kiếm và phân trang ở trình duyệt. API tổng hợp hiện trả dữ liệu vận hành phù hợp cửa hàng nhỏ; chưa tối ưu cho hàng trăm nghìn đơn hoặc có benchmark tải lớn. Tầng nghiệp vụ truy vấn từng thực thể nên có thể tối ưu query/batching sau khi cần tải lớn. Khóa toàn nghiệp vụ ưu tiên tính đúng trong bản này, chưa tối ưu mức song song.

Chưa triển khai FastAPI/SQL Server ra Internet. Bản mới đang chạy trên localhost cổng 8000; bản Sites cũ là một ứng dụng khác và không được cập nhật thành FastAPI.
