# HọcMart (LearnSmart) — Logic code giữa các chức năng

Tài liệu mô tả **cách các chức năng nối với nhau trong code**: request đi qua đâu, dữ liệu nào chung, chức năng nào kích hoạt chức năng nào, và ai được làm gì. Tên hàm, bảng và cột giữ nguyên như trong code.

---

## 1. Kiến trúc tổng thể

```
static/ (SPA HTML/JS)  ──POST /api/shop {action,data}──►  app/main.py  ──►  app/service.py (Service)  ──►  SQL Server
        ▲                                                     │                     │
        └──────────── {result, view} ◄────────────────────────┘                     └─► app/demo_integrations.py (OTP / cổng thanh toán / hãng vận chuyển mô phỏng)
```

| File | Vai trò |
|---|---|
| [app/main.py](app/main.py) | Các endpoint HTTP, kiểm tra request, mở transaction và khóa, bắt lỗi, cookie phiên |
| [app/service.py](app/service.py) | **Toàn bộ nghiệp vụ**: `execute(action)` gọi tới từng nhóm chức năng; `view()` dựng dữ liệu trả về cho giao diện |
| [app/database.py](app/database.py) | Dựng bảng từ `schema.json` + cột/bảng mở rộng + unique index + CHECK constraint |
| [app/security.py](app/security.py) | `digest` (SHA-256), `token`, băm mật khẩu PBKDF2 (600k vòng) |
| [app/demo_integrations.py](app/demo_integrations.py) | Mô phỏng bên ngoài: OTP, thanh toán online, hãng vận chuyển |
| [static/app.js](static/app.js) | Router theo hash, `app.call()`, render |
| [static/store.js](static/store.js) | Cửa hàng, giỏ hàng, báo giá, đặt hàng |
| [static/customer.js](static/customer.js) | Tài khoản, đơn hàng, đổi trả, hỗ trợ, OTP, thanh toán online |
| [static/staff.js](static/staff.js) | Màn hình nội bộ `/staff/*` theo vai trò |

**Điểm mấu chốt:** backend chỉ có **một endpoint nghiệp vụ** là `/api/shop`. Mỗi thao tác là một `action`. Mỗi response luôn kèm **toàn bộ `view`** đã lọc theo quyền, nên frontend không giữ state riêng mà chỉ thay `app.data = view` rồi render lại.

---

## 2. Vòng đời một request `/api/shop`

```mermaid
sequenceDiagram
  participant UI as Frontend (app.call)
  participant M as main.shop()
  participant DB as SQL Server
  participant S as Service
  UI->>M: POST {action, data} + cookie hm_session
  M->>M: context(): token cookie (tạo mới nếu sai định dạng), hash token, hash IP, local?
  M->>M: Kiểm tra Origin, Content-Type JSON, body ≤ 200KB
  M->>DB: BEGIN TRAN, SET XACT_ABORT ON, sp_getapplock('HocMart.Business', Exclusive)
  M->>S: expire_online_orders()  (hủy đơn ONLINE quá hạn)
  M->>S: execute(action, data)
  S->>S: authenticate() → self.u + roles
  S->>S: gọi tới handler, kiểm quyền, ghi dữ liệu
  S->>S: audit(action)  (trừ quote/lookup/codPreview/ticketLookup/refresh)
  M->>S: view()  (đọc lại user, dựng dữ liệu theo vai trò)
  M->>DB: COMMIT (hoặc ROLLBACK toàn bộ nếu có lỗi)
  M-->>UI: {result, view} + Set-Cookie hm_session (7 ngày, HttpOnly, SameSite=Strict)
```

- `GET /api/shop` = `refresh`: không có action, chỉ chạy `expire_online_orders()` và `view()`.
- **Mọi request nghiệp vụ được xếp hàng tuần tự** nhờ applock toàn cục. Tồn kho, đơn, mã giảm giá và thanh toán commit hoặc rollback cùng nhau, nên không có race condition giữa các worker.
- Lỗi: `Fault` → HTTP theo `status`; `IntegrityError` (vi phạm unique/CHECK) → 409; `SQLAlchemyError` → 503.
- Các endpoint khác: `POST /api/files` (upload ảnh), `GET /api/files/{key}`, `GET /api/health`, middleware thêm security headers.

---

## 3. Nền tảng dùng chung (các chức năng khác phụ thuộc vào đây)

### 3.1 Phiên và danh tính
- Cookie `hm_session` (43 ký tự) → `ctx.hash = sha256(token)`. **Khách chưa đăng nhập cũng có danh tính** qua `ctx.hash`, dùng cho giỏ hàng khách, đơn khách, ticket khách và quyền sở hữu file upload.
- `PhienDangNhap.tokenHash` gắn token với tài khoản (7 ngày, có thể thu hồi). `authenticate()` chỉ nhận phiên chưa thu hồi, chưa hết hạn, tài khoản `ACTIVE`.
- `revoke(uid)` thu hồi mọi phiên của tài khoản. Được gọi khi reset mật khẩu, đổi mật khẩu và khi admin sửa tài khoản.

### 3.2 Phân quyền
| Hàm | Ý nghĩa |
|---|---|
| `user()` | Bắt buộc đăng nhập (401) |
| `role(*rs)` | Phải có ít nhất một vai trò trong `rs` (403) |
| `own(o, d)` | Quyền với đơn: chủ tài khoản, **hoặc** đúng phiên khách tạo đơn, **hoặc** biết `mã đơn + SĐT nhận` |
| `assigned_courier(vd)` | Phải là COURIER được phân công vận đơn đó |

Vai trò: `CUSTOMER, ADMIN, SALES, WAREHOUSE, COURIER, ACCOUNTANT`.

### 3.3 Tiện ích ghi vết
- `history(o, status, note)` là **cách duy nhất để đổi `trangThaiDon`**: ghi `LichSuDonHang` rồi cập nhật đơn.
- `return_history(rid, status)` làm việc tương tự cho `YeuCauDoiTra`.
- `notify(uid, msg)` ghi `ThongBao` IN_APP. `audit()` ghi `NhatKyHeThong`.
- `rate(prefix, limit)` giới hạn số lần theo IP trong 15 phút: register 10, login 30, reset 10, otp-send 10, lookup/ticket/ticketLookup 20, upload 30.

### 3.4 Tồn kho (`TonKho`, mỗi biến thể một dòng). Đây là "trục" nối nhiều chức năng nhất

| Cột | Nghĩa |
|---|---|
| `tonThucTe` | Hàng đang có trong kho |
| `tonDaGiu` | Đã giữ cho các đơn chưa xuất |
| `tonHong`, `tonCachLy` | Hàng hỏng / cách ly (không bán được) |
| **Có thể bán** | `tonThucTe − tonDaGiu` (kiểm tra trong `sellable()`) |

| Sự kiện | Chức năng | Thay đổi tồn | Phiếu kho |
|---|---|---|---|
| Đặt hàng | `checkout` | `tonDaGiu += qty` | — |
| Hủy đơn khi chưa xuất | `cancel()` (`daNhaTon=False`) | `tonDaGiu −= qty` | — |
| Bàn giao vận chuyển | `orderStep → HANDED` | `tonThucTe −= qty`, `tonDaGiu −= qty` | `XUAT` (unique mỗi đơn) |
| Nhận hàng hoàn (giao thất bại) | `orderStep → RETURNED` → `inspect()` | `+good` / `+damaged` / `+quarantine` | `HANG_TRA` |
| Kiểm nhận hàng khách trả | `inspectReturn` → `inspect()` | như trên | `HANG_TRA` |
| Nhập kho | `stockReceive` | `tonThucTe += qty` | `NHAP` (POSTED) |
| Kiểm kê điều chỉnh | `stockAdjust` → `approveStock` | `tonThucTe = số đếm` (sau khi duyệt) | `DIEU_CHINH` (PENDING → POSTED/REJECTED) |

Cờ `DonHang.daNhaTon` cho biết đơn đã "nhả" phần tồn giữ (do xuất hoặc hủy), để không trả lại hai lần. CHECK constraint DB đảm bảo `0 ≤ tonDaGiu ≤ tonThucTe`.

### 3.5 Trạng thái thanh toán của đơn
`refresh_payment(oid)` tính lại từ `GiaoDichThanhToan` (SUCCESS):
- `paid` = tổng `COD_COLLECTION` + `ONLINE`; `refunded` = tổng `REFUND`
- → `REFUNDED` (hoàn hết) / `PARTIAL_REFUND` / `PAID` / `UNPAID`

Được gọi từ: `codConfirm`, `finishDemoPayment` (SUCCESS), `refund`.

### 3.6 Cấu hình
`cfg()` = giá trị mặc định ghi đè bởi bảng `ThamSoCauHinh`: `shippingFee`, `freeShippingAt`, `returnDays`, `lowStock`, thông tin cửa hàng. Dùng ở `quote` (phí ship), `checkout` (chụp `returnDays` vào đơn), `view`.

---

## 4. Bản đồ action → handler → quyền

| Nhóm | Action | Handler | Quyền |
|---|---|---|---|
| Tài khoản | `register`, `bootstrap` | `execute` | Ai cũng được; `bootstrap` chỉ từ localhost khi chưa có ADMIN |
| | `login`, `logout`, `resetPassword` | `execute` | Ai cũng được |
| | `profile`, `address`, `wishlist`, `readNotifications` | `execute` | Đã đăng nhập |
| Mua hàng | `cart`, `quote`, `checkout`, `lookup` | `execute` / `quote()` | Ai cũng được (khách dùng phiên) |
| Đơn hàng | `cancelOrder` | `order_action` | Chủ đơn (`own`) |
| | `approveCancel`, `resolveIssue` | | SALES |
| | `stopPacking`, `assignCourier` | | WAREHOUSE |
| | `orderIssue` | | SALES, WAREHOUSE |
| | `orderStep` | | Theo bảng chuyển trạng thái (mục 6) |
| | `remitCOD` | | COURIER được phân công |
| Đổi trả / hoàn | `returnRequest` | `return_action` | Chủ đơn |
| | `returnDecision`, `proposeRefund` | | SALES |
| | `inspectReturn` | | WAREHOUSE |
| | `refund`, `rejectRefund` | | ACCOUNTANT |
| Đối soát COD | `codPreview`, `codConfirm` | `cod` | ACCOUNTANT |
| Quản trị | `saveCategory`, `saveProduct`, `saveVariant`, `saveCoupon`, `saveAccount`, `config` | `admin_action` | ADMIN |
| Kho | `stockReceive`, `stockAdjust` | `stock_action` | WAREHOUSE |
| | `approveStock` | | ACCOUNTANT (không phải người lập phiếu) |
| Đánh giá | `review` / `moderateReview` | `review_action` | Người mua đơn đã giao / SALES |
| Hỗ trợ | `ticket`, `ticketLookup`, `ticketMessage`, `ticketStatus` | `ticket_action` | Khách (phiên/mã+SĐT) hoặc SALES |
| Demo | `requestOtp`, `verifyOtp`, `startOnline`, `finishDemoPayment`, `createDemoShipment`, `demoShippingEvent` | `demo_integrations` | Chỉ khi demo bật **và** localhost |

---

## 5. Luồng mua hàng: Giỏ → Báo giá → Đặt hàng

```mermaid
flowchart LR
  A[cart<br/>thêm/sửa SL] -->|sellable: còn bán + đủ tồn| B[(ChiTietGioHang)]
  B --> C[quote<br/>tính tiền + signature]
  C --> D[checkout<br/>key chống lặp + so signature]
  D --> E[(DonHang + ChiTietDonHang snapshot)]
  D --> F[TonKho.tonDaGiu += qty]
  D --> G[Xóa dòng khỏi giỏ]
  D -->|COD| H[PENDING]
  D -->|ONLINE| I[WAIT_PAYMENT<br/>hạn 30 phút]
```

**Giỏ hàng (`cart()`):** khách thì gắn `maPhienKhach = ctx.hash`, có tài khoản thì gắn `taiKhoanId`. Khi `login`/`register`, `merge()` gộp giỏ khách vào giỏ tài khoản. Dòng nào không còn bán hoặc thiếu tồn thì bỏ qua và trả `mergeNotice`.

**`quote(d)`:**
1. `method` là COD, hoặc ONLINE nếu demo bật.
2. Với mỗi biến thể trong `selected`: phải có trong giỏ, và `sellable()` phải đạt (biến thể, sản phẩm, danh mục đều `ACTIVE` và đủ tồn khả dụng).
3. Mã giảm giá: `ACTIVE`, trong thời hạn, chưa hết `gioiHanTong` (đếm các đơn có `luotKhuyenMaiConTinh=1`), đủ `giaTriDonToiThieu`. Nếu có `gioiHanMoiTaiKhoan` thì bắt buộc đăng nhập.
4. `discount = min(subtotal, %·subtotal hoặc số tiền cố định, mucGiamToiDa)`, phân bổ theo tỷ lệ cho từng dòng, phần dư dồn vào dòng cuối.
5. `shipping = 0` nếu `subtotal ≥ freeShippingAt`, ngược lại `shippingFee`.
6. `signature = sha256(payload)` để khóa giá khách đã thấy.

**`checkout`:**
- `khoaChongLap = digest(chủ sở hữu + key)`: gửi lại cùng key thì trả về đơn cũ (idempotent).
- Gọi lại `quote()`. Nếu signature khác với client gửi lên → **409 "Giá hoặc phí đã thay đổi"**.
- Tạo đơn: chụp snapshot SKU, tên, giá, giảm giá từng dòng, `soNgayDoiTraSnapshot`; giữ tồn; xóa dòng khỏi giỏ; ghi `history` và `notify`.

**Mã giảm giá được "trả lượt"** khi đơn bị hủy: `cancel()` đặt `luotKhuyenMaiConTinh=False`.

**Tra cứu đơn (`lookup`):** `mã đơn + SĐT nhận` trả về đơn và các yêu cầu đổi trả của đơn đó (có rate limit).

---

## 6. Máy trạng thái đơn hàng (`order_action` → `orderStep`)

```mermaid
stateDiagram-v2
  [*] --> WAIT_PAYMENT: checkout ONLINE
  [*] --> PENDING: checkout COD
  WAIT_PAYMENT --> PENDING: finishDemoPayment SUCCESS
  WAIT_PAYMENT --> CANCELLED: quá hanThanhToan (expire_online_orders)
  PENDING --> CONFIRMED: SALES
  CONFIRMED --> PACKING: WAREHOUSE
  PACKING --> PACKED: WAREHOUSE (đối chiếu đủ SKU+SL, kích thước kiện)
  PACKED --> HANDED: WAREHOUSE (tạo VanDon, XUAT kho)
  HANDED --> SHIPPING: WAREHOUSE / COURIER được giao
  SHIPPING --> DELIVERED: COURIER (tiền thu = tienCOD)
  SHIPPING --> EXCEPTION: COURIER (bắt buộc lý do)
  EXCEPTION --> SHIPPING: giao lại
  EXCEPTION --> RETURNING
  RETURNING --> RETURNED: WAREHOUSE (inspect, nhập lại tồn)
  PENDING --> HOLD: orderIssue
  CONFIRMED --> HOLD
  PACKING --> HOLD
  PACKED --> HOLD
  HOLD --> PENDING: resolveIssue (về trạng thái trước)
  PENDING --> CANCELLED: cancelOrder / cancel()
  CONFIRMED --> CANCELLED: approveCancel → stopPacking
  PACKING --> CANCELLED
  PACKED --> CANCELLED
  DELIVERED --> [*]
```

**Quy tắc chung của `orderStep`:**
- Bảng `transitions` quy định cho mỗi trạng thái đích: trạng thái nguồn và vai trò được phép. **Không được nhảy cóc hoặc lùi** (ngoại lệ duy nhất: `EXCEPTION → SHIPPING`).
- Với `SHIPPING / DELIVERED / EXCEPTION / RETURNING`: nếu vận đơn đã có `nguoiGiaoId` thì **chỉ courier đó** được thao tác, WAREHOUSE không thay được.
- Đơn đang có yêu cầu hủy chưa xử lý (khác `REJECTED`) thì bị chặn chuyển trạng thái.
- Mỗi bước cập nhật `VanDon.trangThai`, thêm `LichSuVanChuyen` (mã sự kiện unique), ghi `history` và `notify` khách.

**Tác động phụ theo bước:**
| Bước | Tác động sang chức năng khác |
|---|---|
| `PACKED` | Lưu số kiện, khối lượng, kích thước |
| `HANDED` | Tạo `VanDon` (`tienCOD = tongThanhToan` nếu COD), có thể gán courier, **trừ tồn + phiếu `XUAT`**, `daNhaTon=1`, `banGiaoLuc`. Khi demo bật thì bắt buộc đã có vận đơn mô phỏng |
| `DELIVERED` | `giaoLuc = now` (**mốc tính hạn đổi trả**). Đơn 0 đ → `PAID` ngay |
| `RETURNED` | `inspect()` nhập lại tồn tốt/hỏng/cách ly. Nếu thiếu hàng thì bắt buộc biên bản và báo cho SALES |

### 6.1 Hủy đơn
```mermaid
flowchart TD
  A[cancelOrder - khách] -->|PENDING| X[cancel: nhả tồn giữ, trả lượt mã, CANCELLED]
  A -->|CONFIRMED/PACKING/PACKED| B[YeuCauHuy REQUESTED]
  B -->|SALES approveCancel| C[WAIT_WAREHOUSE]
  B -->|SALES reject| R[REJECTED → đơn đi tiếp]
  C -->|WAREHOUSE stopPacking| X
```
Sau khi `HANDED` thì không hủy trực tiếp được nữa, phải đi qua `EXCEPTION → RETURNING → RETURNED`.

### 6.2 Ngoại lệ trước bàn giao (HOLD)
- `orderIssue` (SALES/WAREHOUSE) lưu `trangThaiTruocNgoaiLe` và `lyDoNgoaiLe`, chuyển đơn sang `HOLD`.
- `resolveIssue` (SALES):
  - Chấp nhận → quay về trạng thái trước đó.
  - Từ chối → nếu trước đó là PENDING/CONFIRMED thì `cancel()` luôn; nếu đã PACKING/PACKED thì tạo `YeuCauHuy WAIT_WAREHOUSE`, chờ kho `stopPacking`.

---

## 7. Dòng tiền

### 7.1 COD: từ giao hàng đến ghi nhận
```mermaid
sequenceDiagram
  participant W as WAREHOUSE
  participant C as COURIER
  participant A as ACCOUNTANT
  W->>W: HANDED → VanDon.tienCOD = tổng đơn; assignCourier
  C->>C: DELIVERED (collectedAmount phải = tienCOD)
  C->>C: remitCOD → VanDon.tienChuyenCOD, maKeCOD
  A->>A: codPreview(rows: hãng, mã vận đơn, số tiền, mã đối soát)
  A->>A: codConfirm (mọi dòng phải MATCH)
  A->>A: GiaoDichThanhToan COD_COLLECTION SUCCESS → refresh_payment → PAID → notify
```
`codPreview` phân loại từng dòng theo thứ tự: `DUPLICATE` → `NOT_FOUND` → `NOT_COD` → `ALREADY` → `NOT_DELIVERED` → `NOT_REMITTED` (courier chưa nộp bảng kê) → `WRONG_REFERENCE` (khác `maKeCOD`) → `MISMATCH` (sai số tiền) → `DUPLICATE` (mã đã dùng) → `MATCH`. DB còn chặn thêm bằng unique `UX_COD_ThuMotLan`: mỗi đơn chỉ thu COD một lần.

### 7.2 Thanh toán online (demo)
`checkout ONLINE` → `WAIT_PAYMENT` → `startOnline` tạo giao dịch `ONLINE PENDING` (gọi lại thì trả về mã cũ) → `finishDemoPayment`:
- `SUCCESS` → `refresh_payment` (PAID), đơn chuyển sang `PENDING`, rồi đi tiếp luồng bình thường.
- Hết hạn → hủy đơn, giao dịch `FAILED`.

### 7.3 Hoàn tiền: chỉ hoàn trên số đã thu
`proposeRefund` yêu cầu `số đề nghị + đang chờ + đã hoàn ≤ đã thu`. Vì vậy **đơn COD phải được đối soát (`codConfirm`) xong mới hoàn được**. `refund` kiểm tra lại điều kiện này lần nữa.

---

## 8. Đổi trả và hoàn tiền

```mermaid
stateDiagram-v2
  [*] --> REQUESTED: returnRequest (khách, đơn DELIVERED, trong soNgayDoiTraSnapshot ngày kể từ giaoLuc)
  REQUESTED --> APPROVED: SALES returnDecision
  REQUESTED --> REJECTED: SALES returnDecision reject
  APPROVED --> INSPECTED: WAREHOUSE inspectReturn (đủ hàng)
  APPROVED --> INSPECTION_MISMATCH: WAREHOUSE inspectReturn (thiếu → báo SALES)
  INSPECTED --> REFUND_PENDING: SALES proposeRefund → DeNghiHoanTien PENDING
  REFUND_PENDING --> REFUNDED: ACCOUNTANT refund → GiaoDichThanhToan REFUND
  REFUND_PENDING --> INSPECTED: ACCOUNTANT rejectRefund
```

- **Tính tiền hoàn mỗi dòng** khi tạo yêu cầu: `net = đơn giá × SL − giảm giá phân bổ`, hoàn theo tỷ lệ, có tính phần đã trả ở các yêu cầu trước để tổng không vượt `net`. Tổng SL trả qua mọi yêu cầu còn hiệu lực ≤ SL đã mua.
- Ảnh đính kèm phải là file do chính phiên hoặc tài khoản đó upload (`files()`).
- `inspectReturn` dùng chung `inspect()` với bước `RETURNED` của đơn: cập nhật tồn, ghi `hangTot/hangHong/hangCachLy` vào `ChiTietYeuCauDoiTra`, tạo phiếu `HANG_TRA`.
- `refund`: mã giao dịch không được trùng (unique `UX_Hoan_ChungTu`), mỗi đề nghị chỉ hoàn một lần (`UX_Hoan_DeNghi`), lưu chứng từ ảnh, sau đó `refresh_payment` → `PARTIAL_REFUND`/`REFUNDED`.

> Lưu ý khi đọc code: chưa có action nào xử lý tiếp yêu cầu ở trạng thái `INSPECTION_MISMATCH` (`proposeRefund` chỉ nhận `INSPECTED`). Hiện SALES chỉ nhận thông báo; muốn xử lý phải bổ sung thêm action.

---

## 9. Kho

- `stockReceive` (WAREHOUSE): cộng `tonThucTe` ngay, phiếu `NHAP` POSTED. Mã chứng từ không được trùng.
- `stockAdjust` (WAREHOUSE): tạo phiếu `DIEU_CHINH PENDING`, ghi `tonTruoc` và `soDemKiemKe`, **chưa đổi tồn**.
- `approveStock` (ACCOUNTANT, **khác người lập**):
  - Duyệt → kiểm tra `tonThucTe` hiện tại vẫn bằng `tonTruoc` (nếu khác thì 409, phải lập lại phiếu) và số đếm ≥ `tonDaGiu`, rồi đặt `tonThucTe = số đếm`.
  - Từ chối → bắt buộc nhập lý do.

---

## 10. Tài khoản, xác thực, OTP

| Action | Logic chính | Liên quan |
|---|---|---|
| `register` | SĐT `0xxxxxxxxx` chưa tồn tại, mật khẩu ≥ 10 ký tự; sinh **mã khôi phục** `HM-…` (lưu dạng hash); gán vai trò CUSTOMER; `session()`; `merge()` giỏ | Giỏ hàng |
| `bootstrap` | Như register nhưng gán ADMIN; chỉ từ localhost khi chưa có ADMIN; seed `ThamSoCauHinh` | Cấu hình |
| `login` | Sai 5 lần thì khóa 15 phút; thành công thì reset bộ đếm, `session()`, `merge()` | Giỏ hàng |
| `resetPassword` | Dùng mã khôi phục (hoặc OTP khi demo) → đổi mật khẩu, sinh mã khôi phục mới, **thu hồi mọi phiên** | Phiên |
| `profile` | Đổi SĐT hoặc mật khẩu phải nhập mật khẩu hiện tại; đổi mật khẩu thì thu hồi phiên và cấp phiên mới | Phiên |
| `address` | Tối đa 20 địa chỉ, luôn có đúng 1 địa chỉ mặc định (có unique index lọc) | Checkout |
| `wishlist` | Bật/tắt `YeuThich` | — |

**OTP (chỉ khi demo bật):** `register`, `resetPassword` và `profile` có đổi SĐT đều **bắt buộc** đi qua `requestOtp` → `verifyOtp`. Khi OTP đúng, `verifyOtp` gọi lại `execute(..., otp_verified=True)`. Mã OTP gắn với phiên trình duyệt (16 ký tự đầu của hash), hết hạn sau 5 phút, sai 5 lần thì khóa.

---

## 11. Quản trị (ADMIN)

- `saveCategory`, `saveProduct` (danh mục phải ACTIVE; thay toàn bộ `AnhSanPham`), `saveVariant` (SKU viết hoa; **tự tạo dòng `TonKho`** khi tạo mới), `saveCoupon` (ngày nhập theo giờ VN, lưu UTC −7h).
- `saveAccount`: không được gán **ADMIN + ACCOUNTANT** cho cùng một tài khoản; không được gỡ hoặc khóa ADMIN đang hoạt động cuối cùng; sửa tài khoản sẽ thu hồi mọi phiên và gán lại vai trò.
- `config`: cập nhật `ThamSoCauHinh`, ảnh hưởng ngay tới `quote` và các đơn mới.
- Ẩn danh mục hoặc sản phẩm (`HIDDEN`) làm `sellable()` thất bại: không thêm vào giỏ hay đặt hàng được nữa, đồng thời biến mất khỏi `view` công khai.

---

## 12. Đánh giá và Hỗ trợ

**Đánh giá:** `review` chỉ dành cho người mua của đơn `DELIVERED`, mỗi dòng đơn đánh giá một lần, tạo ở trạng thái `PENDING`. SALES `moderateReview` chuyển sang `PUBLISHED/HIDDEN/REJECTED` kèm phản hồi. Chỉ đánh giá `PUBLISHED` mới hiện công khai, và ảnh của nó mới đọc công khai được.

**Hỗ trợ (ticket):**
- `ticket`: ai cũng tạo được (rate limit). Nếu kèm mã đơn thì mã đơn phải khớp SĐT.
- Quyền truy cập: SALES, chủ tài khoản, đúng phiên khách, hoặc `mã + SĐT`.
- `ticketMessage`: nhân viên trả lời thì `ANSWERED`, khách nhắn thì `OPEN`. Ticket `CLOSED` thì không nhắn được.
- `ticketStatus`: khách chỉ được mở lại (`OPEN`); các trạng thái khác, phân công (`assignedTo` phải là SALES đang hoạt động) và đổi chủ đề chỉ SALES làm được.

---

## 13. File upload (chung cho nhiều chức năng)

```
POST /api/files  →  kiểm tra Origin + cookie, MIME png/jpg/webp, ≤ 3MB, magic bytes
                 →  TepTaiLen(id, chuPhien=ctx.hash, taiKhoanId)  +  ghi uploads/<key>
                 →  trả url "/api/files/<key>"
```
- Dùng bởi: ảnh danh mục/sản phẩm (ADMIN), ảnh đổi trả, ảnh đánh giá, tin nhắn hỗ trợ, chứng từ hoàn tiền. Khi gắn vào nghiệp vụ, `files()` kiểm tra người gắn chính là chủ file.
- `GET /api/files/{key}`: **công khai** nếu file thuộc sản phẩm/danh mục ACTIVE hoặc đánh giá PUBLISHED (cache 1 giờ). Ngược lại chỉ chủ phiên, chủ tài khoản hoặc nhân viên (ADMIN/SALES/WAREHOUSE/ACCOUNTANT) xem được.

---

## 14. `view()`: dữ liệu trả về theo vai trò

| Phần | Ai thấy |
|---|---|
| `config, categories, products, variants (không có số tồn chi tiết), coupons, reviews PUBLISHED` | Mọi người (chỉ mục ACTIVE) |
| `user, cart, orders, returns, tickets, myReviews, notifications` | Của chính phiên/tài khoản |
| `staff.products/categories/coupons/accounts/operations/audit` | ADMIN |
| `staff.variants` (có tồn thực, giữ, hỏng, cách ly) | ADMIN, WAREHOUSE, ACCOUNTANT |
| `staff.orders, staff.returns` | SALES, WAREHOUSE, ACCOUNTANT |
| `staff.refunds` | SALES, ACCOUNTANT |
| `staff.payments` | ACCOUNTANT |
| `staff.inventory` (phiếu kho) | WAREHOUSE, ACCOUNTANT |
| `staff.reviews, staff.tickets, staff.salesPeople` | SALES |
| `staff.couriers` | WAREHOUSE |
| `staff.deliveries` (kiện được giao cho mình) | COURIER |
| Bảng kê COD trong `order.tracking.statement` | ACCOUNTANT |

---

## 15. Mô phỏng tích hợp ngoài (`demo_integrations.py`)

Chỉ bật khi đủ cả ba điều kiện: `HOCMART_DEMO_GATEWAYS=1`, tên DB bắt đầu bằng `HocMartFastAPI_Test_`, và không đặt `HOCMART_ODBC`. Ngoài ra request phải đến từ localhost.

| Mô phỏng | Nối vào chức năng thật |
|---|---|
| `requestOtp` / `verifyOtp` | Gọi `register` / `resetPassword` / `profile` với `otp_verified=True` |
| `startOnline` / `finishDemoPayment` | Ghi `GiaoDichThanhToan ONLINE`, `refresh_payment`, `history → PENDING` |
| `createDemoShipment` | Tạo `VanDon` hãng `DEMO` khi đơn `PACKED`, là điều kiện để `HANDED` |
| `demoShippingEvent` | Chống trùng theo `eventId`, rồi gọi thẳng `order_action('orderStep')`. Chỉ áp dụng khi vận đơn **chưa** gán courier nội bộ |

---

## 16. Phân tách trách nhiệm (thể hiện trong code)

- **Bán hàng (SALES)** quyết định: xác nhận đơn, duyệt hủy, xử lý ngoại lệ, duyệt đổi trả, **đề nghị** hoàn tiền, kiểm duyệt đánh giá, hỗ trợ.
- **Kho (WAREHOUSE)** thao tác hàng: đóng gói, bàn giao, dừng xuất, kiểm nhận, nhập/kiểm kê, phân công courier.
- **Người giao (COURIER)**: cập nhật giao hàng cho kiện của mình, nộp bảng kê COD.
- **Kế toán (ACCOUNTANT)**: đối soát COD, **thực hiện** hoặc từ chối hoàn tiền, duyệt phiếu điều chỉnh kho (không tự duyệt phiếu do mình lập).
- **Quản trị (ADMIN)**: danh mục, sản phẩm, mã giảm giá, tài khoản, cấu hình; không được kiêm Kế toán.

Chuỗi kiểm soát chéo tiêu biểu: *SALES đề nghị → ACCOUNTANT chi*; *WAREHOUSE lập phiếu điều chỉnh → ACCOUNTANT duyệt*; *COURIER nộp bảng kê → ACCOUNTANT đối soát*.
