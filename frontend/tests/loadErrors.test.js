import test from 'node:test'
import assert from 'node:assert/strict'
import { missingPage, requestError } from '../src/loadErrors.js'

test('Phân biệt hết thời gian kiểm tra và mất kết nối với ứng dụng', () => {
  for (const error of [{code:'ECONNABORTED'}, {code:'ETIMEDOUT'}, {response:{status:504}}])
    assert.match(requestError(error), /hết thời gian/)
  assert.match(requestError({code:'ERR_NETWORK'}), /Không kết nối được với PhishShield/)
  assert.match(requestError({response:{status:422}}), /hợp lệ/)
})

test('Phân biệt sự cố ở trang đích và không hiển thị chi tiết lỗi thô', () => {
  assert.match(missingPage('timeout'), /thời gian chờ/)
  assert.match(missingPage('dns_not_found'), /tên miền/)
  assert.match(missingPage('tls_error'), /HTTPS/)
  for (const code of [403,404,429,502]) assert.match(missingPage('http_'+code), new RegExp(String(code)))
  assert.doesNotMatch(missingPage('raw private text'), /private/)
})
