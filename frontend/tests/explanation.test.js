import test from 'node:test'
import assert from 'node:assert/strict'
import { descriptions, factors } from '../src/explanation.js'

test('Giải thích 37 thuộc tính, bao gồm giá trị 0', () => {
  assert.equal(Object.keys(descriptions).length,37)
  for(const describe of Object.values(descriptions)) assert.ok(describe(0).length > 10)
})
test('Giữ đúng hướng đóng góp, bỏ dữ liệu ước tính và yếu tố trung tính', () => {
  const item = {feature:'HasPasswordField',direction:'phishing',observed:1}
  assert.deepEqual(factors([item,{...item,imputed:true},{...item,observed:null},
    {...item,direction:'neutral'},{...item,feature:'DomainAgeDays',observed:24,direction:'legitimate'}]),
    {phishing:['Trang có ô nhập mật khẩu.'],legitimate:['Tên miền được đăng ký cách đây 24 ngày.']})
})
