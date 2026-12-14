import test from 'node:test'
import assert from 'node:assert/strict'
import { descriptions, factors } from '../src/explanation.js'

const password = {feature:'HasPasswordField',direction:'phishing',observed:1}
const images = {...password,feature:'NoOfImage',observed:0}
const age = {...password,feature:'DomainAgeDays',observed:365,direction:'legitimate'}

test('Cả 37 đặc trưng đều có quan sát và diễn giải', () => {
  assert.equal(Object.keys(descriptions).length,37)
  for(const [describe,context] of Object.values(descriptions)) {
    for (const value of [0,1]) assert.ok(describe(value).length > 10)
    assert.ok(context.length > 20)
  }
})
test('Chọn yếu tố nổi bật nhất mỗi hướng theo thứ tự của API', () => {
  const {highlights,remaining} = factors([password,images,age])
  assert.deepEqual(highlights.map(x=>x.feature),[password.feature,age.feature])
  assert.match(highlights[0].context,/trang đăng nhập thật/)
  assert.match(highlights[1].observation,/một năm/)
  assert.match(remaining[0].observation,/chưa thấy hình ảnh/)
  assert.equal(factors([{...age,direction:'phishing'}]).highlights[0].direction,'phishing')
})
test('Chỉ có một hướng vẫn giới hạn hai dấu hiệu ban đầu', () => {
  const {highlights,remaining} = factors([images,password,{...age,direction:'phishing'}])
  assert.deepEqual(highlights.map(x=>x.feature),[images.feature,password.feature])
  assert.equal(remaining.length,1)
})
test('Không diễn giải dữ liệu thiếu, ước tính, trung tính hoặc không rõ', () => {
  const result = factors([{...password,imputed:true},{...password,observed:null},
    {...password,direction:'neutral'},{...password,feature:'unknown'}])
  assert.deepEqual(result,{highlights:[],remaining:[]})
  assert.deepEqual(factors(),result)
})
