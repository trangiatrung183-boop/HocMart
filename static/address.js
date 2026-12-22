// [SUA-DIA-CHI] FILE MỚI — toàn bộ file này được thêm để tách địa chỉ thành dropdown.
// TÁC DỤNG: Ô nhập địa chỉ giao hàng: dropdown Tỉnh/Thành phố, dropdown Phường/Xã (34 tỉnh/thành, 2 cấp từ 07/2025)
//   và ô tự điền Số nhà, tên đường. Ghép lại vào input ẩn name="address" nên API không đổi.
// NHẬN TỪ: static/store.js (trang thanh toán).
// GỬI ĐẾN / CHUYỂN TIẾP: -> static/vn-address.json : danh sách [tên tỉnh, [tên phường/xã...]]
import {app} from './app.js';
import {e} from './ui.js';

let VN=null,loading=null;
function load(){if(!loading)loading=fetch('/static/vn-address.json').then(r=>r.json()).then(d=>{VN=d;app.render()}).catch(()=>{loading=null});return loading}

// Tách chuỗi "số nhà đường, phường, tỉnh" thành 3 phần nếu khớp danh sách.
function parse(text=''){const parts=String(text).split(',').map(s=>s.trim()).filter(Boolean);let province='',ward='';
  const p=VN?.find(p=>p[0]===parts.at(-1));if(p){province=p[0];parts.pop();if(p[1].includes(parts.at(-1))){ward=parts.pop()}}
  return {street:parts.join(', '),province,ward}}
const wardsOf=province=>VN?.find(p=>p[0]===province)?.[1]||[];
const options=(list,value,placeholder)=>`<option value="">${e(placeholder)}</option>`+list.map(v=>`<option value="${e(v)}" ${v===value?'selected':''}>${e(v)}</option>`).join('');

export function addressFields(text=''){
  if(!VN){load();return `<label class="field"><span>Địa chỉ</span><input disabled placeholder="Đang tải danh sách tỉnh/thành…"></label><input type="hidden" name="address" value="${e(text)}">`}
  const a=parse(text);
  return `<div class="form-grid" data-address>
<label class="field"><span>Tỉnh / Thành phố</span><select name="addrProvince" required>${options(VN.map(p=>p[0]),a.province,'Chọn tỉnh/thành phố')}</select></label>
<label class="field"><span>Phường / Xã</span><select name="addrWard" required ${a.province?'':'disabled'}>${options(wardsOf(a.province),a.ward,a.province?'Chọn phường/xã':'Chọn tỉnh/thành trước')}</select></label>
</div>
<label class="field"><span>Số nhà, tên đường</span><input name="addrStreet" value="${e(a.street)}" placeholder="VD: 12 Nguyễn Trãi" required maxlength="500"></label>
<input type="hidden" name="address" value="${e(text)}">`}

function compose(form){const el=form.elements;el.address.value=[el.addrStreet.value.trim(),el.addrWard.value,el.addrProvince.value].filter(Boolean).join(', ')}

document.addEventListener('change',ev=>{const t=ev.target;if(!t.closest?.('[data-address]'))return;
  if(t.name==='addrProvince'){const w=t.form.elements.addrWard;w.innerHTML=options(wardsOf(t.value),'',t.value?'Chọn phường/xã':'Chọn tỉnh/thành trước');w.disabled=!t.value}
  compose(t.form)});
document.addEventListener('input',ev=>{if(ev.target.name==='addrStreet'&&ev.target.form?.elements.addrProvince)compose(ev.target.form)});
