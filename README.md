## Khởi chạy bản mô phỏng

Sau khi cài các gói trong requirements.txt, chạy `./start-demo.ps1`. Script dùng database riêng `HocMartFastAPI_Test_Demo`, tạo dữ liệu mẫu nếu cần và mở ứng dụng tại http://127.0.0.1:8018/. Trên máy khác, truyền `-Server`, `-Driver` và `-Python` nếu cấu hình khác. Các luồng này dùng dữ liệu mô phỏng.

## Demo bàn giao và đối soát COD

Trên database demo mới, khi máy chủ đã chạy, dùng `python scripts/create_demo_accounts.py --base-url http://127.0.0.1:8018` để tạo các tài khoản theo vai trò. Script lưu thông tin đăng nhập trong LOCAL_ACCOUNTS.md trên máy đang chạy.

1. Đặt đơn COD bằng tài khoản khách hoặc khách vãng lai. Bán hàng xác nhận đơn.
2. Kho mở Đơn hàng, đóng gói, nhập thông tin kiện và tạo vận đơn mô phỏng. Bấm Đã bàn giao, chọn tài khoản người giao và xác nhận.
3. Người giao mở Đơn được giao, bắt đầu giao rồi xác nhận khách đã nhận hàng và đã trả đúng tiền. Bấm Chuyển COD cho kế toán rồi Gửi bảng kê.
4. Kế toán mở Đối soát COD. Ở dòng đơn tương ứng, bấm Kiểm tra bảng kê rồi Xác nhận các dòng khớp. Khoản thu xuất hiện ở mục Khoản thu đã ghi nhận.

Nếu chọn không phân công trong hộp thoại bàn giao, hãng mô phỏng cập nhật trạng thái giao và kế toán nhập bảng kê CSV thủ công. Nhật ký hệ thống là mục riêng của quản trị viên.

# LearnSmart — FastAPI + SQL Server + HTML/CSS/JavaScript

[Hướng dẫn đăng nhập và thực hành một đơn COD từ đầu đến cuối](guide.md)

Đây là bản mới theo lựa chọn công nghệ của bạn. Backend viết bằng **Python/FastAPI**, truy cập **SQL Server** qua SQLAlchemy + pyodbc. Giao diện là **HTML, CSS và JavaScript thuần** dùng ES modules và Fetch API; không cần bước build frontend.

## Mở bản đang chạy

- Cửa hàng: http://127.0.0.1:8000/
- Quản lý: http://127.0.0.1:8000/#/staff
- Tình trạng kết nối: http://127.0.0.1:8000/api/health
- API docs: http://127.0.0.1:8000/docs

Nếu máy chủ đã dừng, mở PowerShell tại thư mục này rồi chạy:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Hoặc chạy `./start.ps1`.

## Cài mới trên máy khác

Yêu cầu Python 3.11+, SQL Server và Microsoft ODBC Driver 18 for SQL Server. Máy hiện tại có Python 3.13 và SQL Server 17, đã kết nối thành công bằng Windows Authentication.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONUTF8 = '1'
$env:HOCMART_SERVER = 'localhost'
$env:HOCMART_DATABASE = 'HocMartFastAPI'
python scripts/init_db.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`init_db.py` tạo database riêng khi chưa tồn tại, tạo bảng và thêm dữ liệu sản phẩm mẫu khi chưa có sản phẩm. Script không xóa database hoặc dữ liệu sẵn có. Tài khoản Windows đang chạy cần quyền tạo database ở lần đầu; khi vận hành chỉ cần quyền trên database `HocMartFastAPI`.

Mặc định dùng kết nối Windows Authentication tới `localhost`, database `HocMartFastAPI`. Có thể cấu hình `HOCMART_SERVER` (ví dụ `localhost\SQLEXPRESS`) và `HOCMART_DATABASE` bằng biến môi trường. Để dùng SQL Authentication hoặc server khác, đặt chuỗi ODBC hoàn chỉnh trong biến `HOCMART_ODBC`. Không ghi mật khẩu kết nối vào mã nguồn hoặc Git. Mẫu giá trị:

```text
DRIVER={ODBC Driver 18 for SQL Server};SERVER=your-server;DATABASE=HocMartFastAPI;UID=your-user;PWD=your-password;Encrypt=yes;TrustServerCertificate=no;
```

Kết nối mặc định cho phát triển cục bộ dùng `TrustServerCertificate=yes`; cấu hình máy chủ thật nên dùng chứng chỉ được tin cậy. Ứng dụng không tự đọc `.env`; đặt biến trong terminal hoặc cấu hình tiến trình chạy.

## Tài khoản và vai trò

Trên cơ sở dữ liệu mới, mở `/#/setup` để tạo quản trị đầu tiên. Khởi tạo chỉ nhận từ localhost. Sau đó tạo các tài khoản bán hàng, kho, người giao hàng và kế toán trong mục **Tài khoản & quyền**.

Để dùng tài khoản trình diễn trên máy hiện tại, xem `LOCAL_ACCOUNTS.md`. Tệp chứa mật khẩu được sinh ngẫu nhiên, bị loại khỏi Git. Trên cửa hàng mới, `python scripts/create_demo_accounts.py` tạo bộ tài khoản mẫu. Để nâng cấp máy đã có bộ tài khoản mẫu, chạy `python scripts/init_db.py`, khởi động lại FastAPI, rồi chạy `python scripts/create_demo_accounts.py --add-courier`. Số đăng nhập và mật khẩu mới nằm ở mục `COURIER` trong `LOCAL_ACCOUNTS.md`.

| Vai trò | Chức năng |
|---|---|
| Khách | Tìm/lọc sản phẩm, biến thể, yêu thích, giỏ, đặt COD, tra cứu, hủy/trả hàng, đánh giá, hỗ trợ, hồ sơ/địa chỉ, thông báo |
| Quản trị | Sản phẩm/SKU/ảnh, danh mục, khuyến mãi, tài khoản/phân quyền, cấu hình, báo cáo vận hành, nhật ký |
| Bán hàng | Xác nhận đơn, ngoại lệ, duyệt hủy/trả, đề nghị hoàn, kiểm duyệt đánh giá, hỗ trợ |
| Kho | Nhập hàng, lập kiểm kê, đối chiếu/đóng gói, bàn giao, phân công vận đơn và nhận hàng trả |
| Người giao hàng | Xem kiện được phân công, báo giao thành công/thất bại, giao lại, thu hộ và gửi bảng kê COD cho kế toán |
| Kế toán | Duyệt kiểm kê, đối soát COD, từ chối hoặc ghi nhận hoàn tiền, báo cáo tài chính |

Quản trị không được làm nghiệp vụ kế toán; hệ thống chặn gán quản trị và kế toán cùng một tài khoản và bảo vệ quản trị hoạt động cuối cùng. API kiểm tra quyền trên từng thao tác.

## Phạm vi nghiệp vụ

- COD hoạt động. Thanh toán online, OTP và vận chuyển mô phỏng được bật bằng start-demo.ps1.
- Không kết nối SMS gateway, payment gateway hoặc đơn vị vận chuyển.
- Quên mật khẩu dùng mã khôi phục ngẫu nhiên được cấp khi tạo tài khoản. Chỉ lưu hash của mã; dùng thành công thì đổi mã và thu hồi phiên. Khi mất mã, quản trị xác minh người dùng và cấp lại mật khẩu/mã.
- Kho chọn tài khoản người giao khi bàn giao. Người giao xác nhận số tiền thu của khách và gửi bảng kê khi chuyển tiền về cửa hàng. Kế toán kiểm tra rồi ghi thu.
- Hoàn tiền thực hiện bên ngoài, kế toán ghi nhận mã chứng từ duy nhất và ảnh chứng từ. Website không tự chuyển tiền.

Luồng thuận: **đặt hàng → bán hàng xác nhận → kho lấy/đóng gói → đối chiếu đủ SKU/số lượng và thông tin kiện → bàn giao → đang giao → khách nhận hàng, trả COD → người giao chuyển tiền và gửi bảng kê → kế toán đối soát COD**.

Tạo đơn giữ tồn. Bàn giao mới trừ tồn thực tế và nhả tồn giữ, đồng thời lập phiếu xuất duy nhất. Hủy trước xác nhận nhả tồn ngay; hủy khi kho đã xử lý phải chờ kho xác nhận dừng. Có nhánh ngoại lệ trước bàn giao, giao thất bại, giao lại, chuyển hoàn và kiểm nhận hàng hoàn.

Khách trả từng phần trong hạn chính sách snapshot của đơn. Bán hàng duyệt → kho phân loại tốt/hỏng/cách ly → bán hàng đề nghị hoàn → kế toán từ chối hoặc ghi nhận hoàn thực tế. Tổng đã hoàn và đang đề nghị không vượt khoản đã thu; COD chưa đối soát chưa được đề nghị hoàn.

Đối soát COD hiển thị đơn đã giao chờ đối soát và bảng kê người giao gửi. Kế toán cũng có thể nhập CSV hoặc văn bản với các cột `provider,trackingCode,amount,reference`. Kiểm tra trước, chỉ xác nhận các dòng khớp. Hệ thống nhận diện lệch tiền, trùng, chưa giao, không thấy đơn và đã đối soát.

## Cơ sở dữ liệu

- Database chính: `HocMartFastAPI`.
- **36 bảng có tên/cột/khóa theo tài liệu ERD**, được trích trong `app/schema.json` và hiện thực bằng SQLAlchemy Core ở `app/database.py`.
- Thêm 3 bảng: `YeuThich`, `TepTaiLen`, `GioiHanTruyCap`.
- Các cột bổ sung trong bảng gốc phục vụ phiên khách, khôi phục không SMS, sản phẩm nổi bật/minh họa, ảnh chứng từ hoàn tiền và kiểm nhận; liệt kê trong `IMPLEMENTATION.md`.
- Có PK, FK, UNIQUE, filtered unique index và CHECK cho tồn, tiền, số lượng, điểm đánh giá, giỏ theo tài khoản XOR phiên khách, COD/phiếu xuất duy nhất.
- Dữ liệu nghiệp vụ chính được lưu bằng cột và bảng quan hệ. Tệp ảnh nằm ở `uploads/`, có metadata/quyền sở hữu trong SQL Server. Ảnh riêng tư có kiểm tra quyền; ảnh sản phẩm/danh mục và đánh giá đã duyệt được phép hiển thị.
- `sql/schema.sql` là DDL đầy đủ, gồm bảng, khóa ngoại, chỉ mục và CHECK. Chỉ chạy DDL này trong database rỗng; dùng `init_db.py` cho khởi tạo thông thường.

Mỗi nghiệp vụ chạy trong SQL transaction với `SET XACT_ABORT ON`. `sp_getapplock` giữ khóa giao dịch trong database để các cập nhật đơn/tồn/coupon/tiền đồng bộ giữa nhiều worker. Đây là cách xử lý phù hợp bản chạy nhỏ; khóa toàn nghiệp vụ làm giảm khả năng xử lý song song khi lượng truy cập lớn. Có thể cải tiến sang khóa hàng/phạm vi với load test khi cần mở rộng.

## Kiểm thử

```powershell
$env:PYTHONUTF8 = '1'
python tests/test_api.py
```

Script tạo database riêng `HocMartFastAPI_Test_<mã ngẫu nhiên>`, không dùng dữ liệu cửa hàng chính, và giữ database thử lại để kiểm tra bằng SSMS. Nếu có `HOCMART_ODBC`, phải bỏ biến này trước khi chạy để đảm bảo cách ly database. Không tự xóa database thử.

Các kiểm tra đã qua: FastAPI + SQL Server thật, các vai trò vận hành, đăng ký không tự nâng quyền, giỏ/coupon, giá/chống tạo đơn lặp, đối chiếu đóng gói, xuất kho duy nhất, giao lại, đối soát lệch/khớp/chống trùng, trả một phần, hoàn tiền, kiểm duyệt đánh giá, hội thoại, CSRF, tranh chấp số hàng cuối, CHECK tồn âm, tệp riêng tư và bảo vệ quản trị cuối.

Đã kiểm tra cú pháp các module JavaScript và Python, cùng luồng thêm giỏ → đặt COD bằng trình duyệt. Giao diện không cần Node.js/npm để chạy.

## Cấu trúc

```text
app/main.py        FastAPI, cookie, transaction, upload/file authorization
app/service.py     Nghiệp vụ, phân quyền, truy vấn và dữ liệu trả về
app/security.py    PBKDF2, hash token, mã khôi phục
app/database.py    SQLAlchemy schema, SQL Server engine
app/schema.json    36 bảng / 290 cột từ tài liệu gốc
app/seed.json      Danh mục/sản phẩm/SKU mẫu
static/index.html HTML chính
static/style.css  CSS responsive
static/app.js     Khung trang, sự kiện, Fetch API
static/store.js   Trang chủ/sản phẩm/giỏ/checkout
static/customer.js Tài khoản, đơn hàng, đổi trả, hỗ trợ
static/staff.js   Các màn hình quản trị/vận hành/kế toán
static/ui.js      Hàm dựng HTML an toàn, SVG và thành phần dùng chung
sql/schema.sql    DDL SQL Server
scripts/          Khởi tạo dữ liệu và tài khoản trình diễn
tests/test_api.py Kiểm thử tích hợp với SQL Server
```

Bản `hocmart/` và đường dẫn hosted đã tạo trước đó là bản công nghệ cũ. Bản FastAPI này chạy tại cổng **8000** và lưu trong thư mục **hocmart-fastapi**. Chưa triển khai FastAPI/SQL Server lên máy chủ Internet.
