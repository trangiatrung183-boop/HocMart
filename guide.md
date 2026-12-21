# LearnSmart | Hướng dẫn đăng nhập và thực hành đơn COD

COD là **thanh toán khi nhận hàng**. Trong bài thực hành này, bạn sẽ đóng lần lượt năm vai để mua hai cuốn vở, giao cho khách và ghi nhận tiền thu hộ. Một đơn hoàn thành luồng thuận khi khách thấy cả **Đã giao** và **Đã thanh toán**.

Nếu cửa hàng đã mở sẵn, bắt đầu ở [Đăng nhập lần đầu](#2-đăng-nhập-lần-đầu). Theo thứ tự [Khách đặt đơn](#3-khách-hàng-đặt-đơn-mẫu) → [Bán hàng xác nhận](#4-bán-hàng-xác-nhận-đơn) → [Kho bàn giao và người giao thu COD](#5-kho-đóng-gói-bàn-giao-và-giao-hàng) → [Kế toán ghi thu](#6-kế-toán-đối-soát-và-ghi-thu-cod).

## 1. Mở cửa hàng

Mở [LearnSmart trên máy đang chạy FastAPI](http://127.0.0.1:8000/). Bạn thấy tên **LearnSmart** và mục **Tất cả sản phẩm** là đã vào đúng bản.

Nếu trình duyệt báo không kết nối được, mở thư mục `hocmart-fastapi` trong File Explorer. Gõ `powershell` vào thanh địa chỉ rồi nhấn Enter. Trên máy đã cài dự án, chạy lệnh sau và giữ cửa sổ đó mở trong lúc demo.

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Nếu nhóm cài thư viện trong `.venv`, chạy `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` trong thư mục dự án. Nếu dùng SQL Server Express hoặc tên database riêng, đặt lại các biến kết nối như lúc cài đặt trong cửa sổ PowerShell này.

Nếu đây là **máy mới**, làm phần **Cài mới trên máy khác** trong [README.md](README.md) để cài thư viện, kết nối SQL Server và tạo dữ liệu sản phẩm mẫu. Khi [trang kiểm tra kết nối](http://127.0.0.1:8000/api/health) hiện `"status":"ok"`, quay lại cửa hàng. Địa chỉ `127.0.0.1` luôn trỏ tới chính máy đang mở trình duyệt.

## 2. Đăng nhập lần đầu

### Máy của nhóm đã có tài khoản mẫu

1. Mở tệp **LOCAL_ACCOUNTS.md** trong cùng thư mục với hướng dẫn này. Tìm đúng mục vai trò trong bảng dưới. Sao chép phần chữ ở dòng **Mật khẩu**, bỏ hai dấu huyền bao quanh nếu mở bằng trình soạn thảo.
2. Vào [Đăng nhập](http://127.0.0.1:8000/#/auth). Nhập **Số điện thoại** và mật khẩu vừa lấy. Nhấn nút **Đăng nhập** bên dưới ô mật khẩu. Số điện thoại có 10 chữ số, bắt đầu bằng 0.
3. Nhân viên đăng nhập thành công sẽ thấy **Không gian làm việc** với tên và vai trò ở đầu trang. Người giao vào thẳng **Đơn được giao**. Có thể mở lại [Quản lý](http://127.0.0.1:8000/#/staff) bất kỳ lúc nào.

| Mục trong tệp tài khoản mẫu | Số đăng nhập trên máy của nhóm | Dùng ở bước nào |
|---|---|---|
| `ADMIN` | `0900000001` | Quản trị viên cấp tài khoản hoặc đặt lại mật khẩu |
| `SALES` | `0900000002` | Bán hàng xác nhận đơn, xử lý hủy và đổi trả |
| `WAREHOUSE` | `0900000003` | Nhân viên kho đóng gói và phân công vận đơn |
| `ACCOUNTANT` | `0900000004` | Kế toán đối soát COD và ghi nhận hoàn tiền |
| `COURIER` | Xem mục `COURIER` trong `LOCAL_ACCOUNTS.md` | Người giao cập nhật vận đơn, thu tiền và gửi bảng kê cho kế toán |

**Khách hàng** tự tạo tài khoản ở trang **Đăng nhập → Đăng ký**. Điền họ tên, số điện thoại thử chưa ai dùng và mật khẩu từ 10 ký tự. Nhấn **Tạo tài khoản**, lưu riêng mã khôi phục, rồi nhấn **Tôi đã lưu mã**. Bạn sẽ vào trang tài khoản và có thể mua hàng. Khách vãng lai cũng đặt COD được và tra cứu bằng mã đơn cùng số điện thoại nhận hàng.

**Vì sao không lấy mật khẩu từ SQL Server?** Cột `TaiKhoan.matKhauHash` lưu kết quả băm một chiều có salt. Khi bạn nhập mật khẩu gốc, LearnSmart băm lại để kiểm tra. Chuỗi trong cột đó không dùng để đăng nhập hoặc suy ngược ra mật khẩu. Tệp tài khoản mẫu chỉ dùng cục bộ và ghi mật khẩu tại thời điểm tạo. Nếu chủ tài khoản đã đổi mật khẩu, dùng mật khẩu mới. Giữ riêng tệp này khi chia sẻ bài tập.

### Máy mới hoặc thiếu tài khoản nhân viên

1. Với database vừa khởi tạo, mở [Khởi tạo cửa hàng](http://127.0.0.1:8000/#/setup) trên máy chạy FastAPI. Nhập họ tên, số điện thoại, mật khẩu từ 10 ký tự. Nhấn **Khởi tạo LearnSmart**, lưu mã khôi phục và nhấn **Tôi đã lưu mã**.
2. Trong **Quản lý → Tài khoản & quyền**, nhấn **+ Thêm tài khoản**. Điền họ tên, một số điện thoại riêng và **Mật khẩu ban đầu**. Chỉ tích vai trò cần cấp, bỏ chọn **Khách hàng** nếu đã được tích sẵn. Nhấn **Lưu thay đổi**.
3. Giao riêng số điện thoại, mật khẩu ban đầu và mã khôi phục vừa hiện cho chủ tài khoản. Lặp lại để có bốn tài khoản **Bán hàng**, **Nhân viên kho**, **Người giao hàng** và **Kế toán**. Người mua dùng tài khoản khách ở phần trên. Trên máy mới, dùng các số nhóm vừa tạo.
4. Nếu database đã có quản trị, đăng nhập bằng tài khoản quản trị hiện có và làm từ bước 2.

### Khi quên mật khẩu

Tại trang đăng nhập, nhấn **Quên mật khẩu?**, nhập số điện thoại, mã khôi phục đã lưu và mật khẩu mới. Nhấn **Đổi mật khẩu**, lưu mã khôi phục mới, nhấn **Tôi đã lưu mã** rồi đăng nhập lại. Nếu mất cả mã, nhờ quản trị viên xác minh và mở **Tài khoản & quyền → Chỉnh sửa → Đặt lại mật khẩu**, nhập mật khẩu mới và lưu. Các phiên cũ bị thu hồi. Luồng khôi phục này dùng mã đã lưu và không cần SMS.

### Đổi vai trên một máy

Nhấn **Đăng xuất** ở thanh bên của trang quản lý hoặc trong **Tài khoản** của khách, rồi đăng nhập vai kế tiếp. Các tab thông thường trong cùng trình duyệt dùng chung phiên. Muốn giữ hai vai cùng lúc, mở một vai ở cửa sổ thường, vai kia ở cửa sổ riêng tư. Khi một người khác vừa cập nhật đơn, nhấn **Cập nhật dữ liệu** ở trang quản lý hoặc tải lại trang khách.

## 3. Khách hàng đặt đơn mẫu

1. Ở trang chủ, bấm dấu **+** trên thẻ **Vở kẻ ngang Pastel** để mở chi tiết sản phẩm. Chọn phân loại **Xanh mint**, nhập số lượng **2**, nhấn **Thêm vào giỏ**. Nếu mẫu này hết, chọn phân loại còn hàng và dùng tổng tiền thực tế của bạn ở các bước sau.
2. Nhấn biểu tượng **Giỏ hàng** ở đầu trang. Tích dòng sản phẩm cần mua, kiểm tra số lượng rồi nhấn **Tiến hành đặt hàng**. Giỏ hàng chưa giữ tồn kho.
3. Điền **Họ và tên**, **Số điện thoại** và **Địa chỉ đầy đủ** của người nhận. Để trống mã giảm giá trong lần thử đầu. Nếu muốn thử mã đủ điều kiện, nhập mã rồi nhấn **Áp dụng**.
4. Giữ lựa chọn **Thanh toán khi nhận hàng (COD)**. Lựa chọn **Thanh toán trực tuyến** hiện **Sắp ra mắt**. Nhấn **Tính tổng đơn hàng** nếu chưa thấy tổng. Với giá và phí mẫu, hai cuốn vở giá 32.000 đồng/cuốn cộng 25.000 đồng phí giao sẽ cho **Tổng thanh toán 89.000 đồng**.
5. Tích **Tôi xác nhận thông tin và thanh toán khi nhận hàng**, nhấn **Đặt hàng COD**. Ở trang chi tiết, ghi lại **mã đơn**, **số điện thoại nhận hàng** và **Tổng thanh toán**. Đơn phải hiện **Chờ xác nhận · Chưa thu tiền**. Lúc này hệ thống đã giữ hàng cho đơn.
6. Để tìm lại đơn, vào **Tài khoản → Đơn hàng → Chi tiết**, hoặc mở [Tra cứu đơn hàng](http://127.0.0.1:8000/#/track) và nhập mã đơn cùng số điện thoại nhận hàng. Đọc phần **Hành trình đơn hàng** để xem các lần cập nhật.

## 4. Bán hàng xác nhận đơn

1. Đăng nhập vai **Bán hàng**. Chọn **Quản lý → Đơn hàng**, dán mã đơn vào ô tìm trong danh sách rồi nhấn **Chi tiết**.
2. Cuộn tới khung **Xử lý đơn** bên dưới bảng. Đối chiếu thông tin người nhận, sản phẩm, số lượng và tổng tiền với đơn của khách.
3. Nhấn nút **Đã xác nhận**, sau đó **Xác nhận cập nhật** trong hộp thoại. Dòng đơn chuyển từ **Chờ xác nhận** sang **Đã xác nhận**. Đến đây chuyển cho **Nhân viên kho**.

## 5. Kho đóng gói, bàn giao và giao hàng

Đăng nhập vai **Nhân viên kho**, chọn **Đơn hàng → Chi tiết** của đúng mã đơn. Các nút trong khung **Xử lý đơn** mang tên trạng thái sắp chuyển tới. Sau mỗi thao tác bên dưới, nhấn **Xác nhận cập nhật**.

| Khi nào thực hiện | Nút cần nhấn và dữ liệu cần điền | Kết quả cần thấy |
|---|---|---|
| Kho bắt đầu lấy hàng | Nhấn **Đang đóng gói**. Lấy đúng SKU (mã phân loại) và số lượng trên đơn. | Đơn hiện **Đang đóng gói**. |
| Đã kiểm đủ hàng | Nhấn **Đã đóng gói**. Tích từng dòng SKU đã đối chiếu. Với kiện mẫu, nhập **1** kiện, **500** gram, dài **30**, rộng **20**, cao **10** cm. | Đơn hiện **Đã đóng gói**. |
| Giao kiện cho người vận chuyển | Nhấn **Đã bàn giao**. Chọn **Tài khoản người giao** của người sẽ nhận kiện. Nhập **Đơn vị / người giao hàng** là `Giao nội bộ`, **Mã vận đơn / mã giao nội bộ** là `LS-VD-001`. Mỗi lần demo dùng mã mới. | Đơn hiện **Đã bàn giao**. Hệ thống lập phiếu xuất, trừ tồn thực tế và giải phóng phần đã giữ. |

Với đơn đã bàn giao từ trước, kho có thể mở **Chi tiết → Phân công người giao** để giao vận đơn cho tài khoản mẫu.

Đăng xuất khỏi tài khoản kho. Đăng nhập bằng tài khoản **COURIER**, mở **Đơn được giao** và tìm đúng mã vận đơn.

1. Nhấn **Bắt đầu giao → Xác nhận cập nhật** khi nhận kiện. Khách thấy trạng thái **Đang giao**.
2. Khi khách nhận kiện và trả tiền, nhấn **Khách đã nhận hàng**. Nhập số tiền COD vừa thu rồi xác nhận. Khách thấy **Đã giao** và **Đã trả COD cho người giao · Chờ đối soát**.
3. Khi bàn giao tiền cho cửa hàng, nhấn **Chuyển COD cho kế toán**, kiểm tra số tiền thực chuyển rồi nhấn **Gửi bảng kê**. Hệ thống cấp mã bảng kê cho vận đơn.

## 6. Kế toán đối soát và ghi thu COD

Đối soát là so khoản người giao bàn giao lại cho cửa hàng với số phải thu trên đơn. Trong bài tập, dùng số liệu giả lập của nhóm. Chỉ xác nhận dòng tương ứng với khoản đã nhận.

1. Đăng nhập vai **Kế toán**, mở **Quản lý → Đối soát COD**.
2. Tìm đơn trong **Đơn COD chờ đối soát**. Nếu còn ghi **Chờ người giao chuyển COD**, người giao cần gửi bảng kê ở bước 5. Khi có số tiền thực chuyển, nhấn **Kiểm tra bảng kê**. So tên đơn vị, mã vận đơn, số tiền và mã tham chiếu với khoản thực nhận.
3. Khi kết quả là **Khớp**, nhấn **Xác nhận các dòng khớp**. Khoản thu xuất hiện trong **Khoản thu đã ghi nhận**. Khách tải lại chi tiết đơn để thấy **Đã giao · Đã thanh toán** và số tiền cửa hàng đã ghi thu.
4. Kế toán có thể xem khoản vừa thu trong **Báo cáo**, lọc theo ngày và chọn **Xuất CSV**.

Với bảng kê ngoài hệ thống, có thể dán các dòng CSV hoặc dùng **Nhập tệp CSV**, sau đó nhấn **Kiểm tra bảng đối soát**. Thay ví dụ bằng số liệu và mã tham chiếu từ bên giao. Với vận đơn được phân công trên web, dùng đúng mã bảng kê do người giao gửi.

   ```csv
   provider,trackingCode,amount,reference
   Giao nội bộ,LS-VD-001,89000,LS-THU-001
   ```

| Kết quả kiểm tra | Cách xử lý |
|---|---|
| **Không thấy đơn** | Mở chi tiết đơn, sao chép lại tên người/đơn vị giao và mã vận đơn ở phần thông tin nhận hàng. |
| **Chưa giao** | Kiểm tra tình trạng giao với người phụ trách vận đơn. Chạy lại đối soát sau khi giao thành công. |
| **Lệch tiền** | So tổng đơn với bảng bàn giao. Nếu gõ sai, sửa bản nhập rồi kiểm tra lại. Nếu thực thu khác số phải thu, làm rõ khoản lệch với người giao. Người giao có thể dùng **Sửa số tiền chuyển** để cập nhật bảng kê khi đã bàn giao bù. |
| **Trùng lặp** | Kiểm tra dòng bị lặp, mã vận đơn và mã tham chiếu trong bảng hoặc giao dịch trước. Mỗi khoản thu chỉ ghi một lần. |
| **Đã đối soát** | Tìm giao dịch trong **Khoản thu đã ghi nhận**. Đơn đó đã có khoản thu. |

## 7. Thử các tình huống khác

Dùng **đơn mới** cho nhánh hủy và giao thất bại. Dùng **đơn đã giao và đối soát** ở trên để thử trả một cuốn vở và hoàn tiền. Như vậy bạn có thể xem lại kết quả của cả ba tình huống.

### Khách muốn hủy hoặc kho phát hiện sự cố

- **Chờ xác nhận.** Khách mở chi tiết đơn, nhấn **Hủy đơn hàng**, nhập lý do và nhấn **Gửi yêu cầu hủy**. Trạng thái chuyển **Đã hủy**, lượng hàng đang giữ được trả lại.
- **Đã xác nhận, kho chưa bắt đầu đóng gói.** Khách gửi yêu cầu như trên. Bán hàng mở **Đơn hàng → Chi tiết → Duyệt hủy** để hoàn tất hoặc chọn **Từ chối hủy** và nêu lý do.
- **Đang đóng gói hoặc Đã đóng gói.** Sau khi bán hàng duyệt, yêu cầu hiện **Chờ kho dừng**. Kho dừng xuất kiện, mở chi tiết, nhấn **Xác nhận kho đã dừng xuất**, nhập lý do rồi xác nhận. Lúc đó đơn mới hủy và nhả hàng giữ.
- **Sự cố trước khi bàn giao**, chẳng hạn phát hiện bìa vở bị hỏng. Kho hoặc bán hàng mở chi tiết, chọn **Báo ngoại lệ**, ghi lý do. Bán hàng chọn **Đã khắc phục** để tiếp tục ở bước trước đó, hoặc **Không thể đáp ứng** và giải thích. Kiện đã vào khâu đóng gói cần kho xác nhận dừng xuất khi hủy.
- **Kiện đã bàn giao.** Khách vào **Liên hệ hỗ trợ** trong chi tiết đơn, cung cấp mã đơn. Nếu khách từ chối nhận, người giao dùng nhánh giao thất bại bên dưới. Nếu khách đã nhận, dùng **Yêu cầu đổi trả**.

### Giao thất bại, giao lại hoặc chuyển hoàn

1. Trong **Đơn được giao**, người giao chọn **Giao chưa thành công**, ghi nguyên nhân và nhấn **Xác nhận cập nhật**.
2. Nếu đã hẹn được khách, chọn **Giao lại**. Đơn quay lại **Đang giao**. Khi khách nhận, nhấn **Khách đã nhận hàng**, ghi số tiền thu rồi chuyển COD.
3. Nếu kiện được gửi về cửa hàng, chọn **Chuyển hoàn về kho**. Khi hàng thực sự về kho, nhân viên kho mở chi tiết đơn và nhấn **Kiểm nhận hàng hoàn**, nhập số lượng **Tốt**, **Hỏng**, **Cách ly** theo từng dòng, ghi biên bản rồi **Xác nhận kiểm nhận**. Tổng ba loại phải bằng số lượng trả của dòng. Nếu hàng về thiếu, giữ việc kiểm nhận ở trạng thái chờ và làm rõ số thiếu.
4. Kiểm tra đơn hiện **Đã nhận hoàn**. Chỉ hàng tốt được cộng lại vào tồn bán được. Với đơn COD giao thất bại chưa thu tiền, kết thúc tại đây.

### Khách đã nhận, muốn trả một phần và nhận lại tiền

| Người thao tác | Các bước trên màn hình |
|---|---|
| **Khách** | Trong thời hạn ghi trên đơn (mặc định 7 ngày từ lúc giao), vào **Chi tiết → Yêu cầu đổi trả**. Nhập **1** ở dòng cuốn vở cần trả, giữ **0** cho các dòng khác, điền lý do, đính kèm ảnh nếu có rồi nhấn **Gửi yêu cầu**. Ghi lại mã yêu cầu đổi trả. |
| **Bán hàng** | Vào **Đổi trả → Xử lý → Duyệt yêu cầu**, nhập hướng dẫn gửi hàng về và nhấn **Xác nhận**. Nếu từ chối, chọn **Từ chối** và ghi lý do. |
| **Kho** | Khi nhận được hàng, vào **Đổi trả → Xử lý → Kiểm nhận**. Ví dụ nhận một cuốn còn bán được thì nhập **Tốt 1, Hỏng 0, Cách ly 0**. Ghi biên bản, nhấn **Xác nhận kiểm nhận**. |
| **Bán hàng** | Mở lại yêu cầu **Đã kiểm nhận**, chọn **Đề nghị hoàn tiền**. Nhập thông tin người nhận hoàn và xác nhận. Đơn cần có khoản thu COD đã đối soát để lập đề nghị. |
| **Kế toán** | Vào **Hoàn tiền**. Đối chiếu người nhận và số tiền. Khi demo, mô phỏng việc hoàn tiền bên ngoài bằng chứng từ giả của nhóm. Chọn **Ghi nhận hoàn tiền**, nhập mã chứng từ mới, đính kèm ảnh chứng từ nếu có, tích ô xác nhận rồi nhấn **Xác nhận đã hoàn tiền**. Nếu thông tin sai, chọn **Từ chối**, nêu lý do để bán hàng sửa và lập lại đề nghị. |
| **Khách** | Tải lại chi tiết đơn, kiểm tra **Đã hoàn** và trạng thái thanh toán. Với đơn mẫu 89.000 đồng, trả một cuốn giá 32.000 đồng sẽ thấy **Cửa hàng đã ghi thu 89.000 đồng**, **Đã hoàn 32.000 đồng**, **Đã hoàn một phần**. Trạng thái giao của đơn vẫn là **Đã giao**. |

Số tiền hoàn dựa trên giá hàng sau phần giảm giá của dòng đó. Để đổi sang màu hoặc SKU khác, hoàn tất trả/hoàn rồi đặt đơn mới cho sản phẩm muốn mua.

## 8. Khi bị kẹt giữa buổi demo

| Bạn gặp gì? | Làm gì tiếp? |
|---|---|
| Nhập đúng số nhưng đăng nhập thất bại | Kiểm tra vai trò, mật khẩu hiện tại và dấu huyền nếu sao chép từ Markdown. Sau 5 lần sai, tài khoản tạm khóa 15 phút. Nếu quên mật khẩu, dùng cách khôi phục ở mục 2. |
| Mở quản lý nhưng thiếu nút | Kiểm tra vai trò ghi ở đầu trang, trạng thái đơn và yêu cầu hủy đang chờ. Nhấn **Cập nhật dữ liệu**, chọn lại đúng đơn và cuộn xuống khung **Xử lý đơn**. |
| Chưa thấy nút **Đặt hàng COD** | Vào giỏ, tích ít nhất một sản phẩm. Ở bước đặt hàng, nhấn **Tính tổng đơn hàng**, kiểm tra thông tin và tích xác nhận. Nếu tồn hoặc giá vừa đổi, tính lại tổng. |
| Đặt được đơn nhưng chưa thấy tiền thu | Tra đúng mã đơn. Kiểm tra người giao đã xác nhận khách nhận kiện và gửi bảng kê. Kế toán mở **Đối soát COD**, kiểm tra bảng kê và nhấn **Xác nhận các dòng khớp**. |
| Cần trình bày kết quả cho nhóm | Mở **Hành trình đơn hàng** ở chi tiết đơn, **Kho hàng → Phiếu kho** bằng tài khoản kho và **Đối soát COD → Khoản thu đã ghi nhận** bằng tài khoản kế toán. Ba màn hình cho thấy thời điểm giao, xuất kho và ghi thu. |
