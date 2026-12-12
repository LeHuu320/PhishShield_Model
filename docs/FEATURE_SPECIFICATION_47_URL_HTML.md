# PhishShield AI – Feature Specification & Audit (47 URL/HTML-DOM)

> Trạng thái tài liệu: kiểm toán implementation hiện tại, chưa phải xác nhận công thức gốc PhiUSIIL.
> Phạm vi: 19 URL/Domain + 28 HTML/DOM = 47 thuộc tính. 19 RDAP/DNS được kiểm toán ở tài liệu riêng.
> Nguồn trong repository: `PhishShield_Week4_Model_Training_V2.ipynb`, `backend/app/services/url_feature_extractor.py`, `backend/app/services/html_dom_feature_extractor.py`.

## 1. Kết luận điều hành

- Notebook V2 khai báo đúng 19 URL/Domain, 28 HTML/DOM và 19 RDAP/DNS; tổng 66 tên cột duy nhất.
- Backend hiện cũng khai báo đúng 19 + 28 tên cột và thứ tự riêng cho hai nhóm.
- Tuy nhiên, **đúng tên và thứ tự cột không chứng minh cùng định nghĩa/công thức**. Các extractor ghi rõ nhiều công thức là heuristic/tái tạo.
- **Đính chính sau khi đọc trực tiếp CSV:** `CharContinuationRate` có giá trị thực trong Dataset (ví dụ 1.0, 0.8666667, 0.625); Backend hiện trả `None`, nên đây là sai lệch parity rõ ràng, không phải cột vốn thiếu trong dữ liệu. Vì V2 huấn luyện với cột này, inference đang làm mất tín hiệu đã học khi luôn truyền `None`.
- Các thuộc tính HTML/DOM phụ thuộc việc tải trang. Khi fetch lỗi, extractor trả `None` cho cả 28 trường; không được diễn giải như các giá trị 0 hoặc bằng chứng phishing.
- `NoOfExternalRef` là số lượng liên kết ngoài được đếm theo quy tắc hiện tại, không phải một chỉ báo độc lập đủ để kết luận phishing.

## 2. Trạng thái tin cậy

- **Đối chiếu cấu trúc cao**: phép đo đơn giản, xác định trực tiếp từ URL/HTML hoặc cờ giao thức; vẫn cần xác nhận cách chuẩn hóa đúng với dataset.
- **Tái tạo/heuristic**: định nghĩa do implementation hiện tại đặt ra; chưa có bằng chứng nó giống cách sinh cột trong PhiUSIIL.
- **Chưa tái tạo**: chưa có công thức tương thích. Riêng `CharContinuationRate`, Dataset có giá trị nhưng Backend chưa tái tạo được, cần khôi phục công thức hoặc thiết kế lại và huấn luyện lại.
- Không có thuộc tính nào trong tài liệu này được gắn nhãn “công thức gốc đã xác minh” chỉ dựa trên source code hiện tại.

## 3. 19 thuộc tính URL/Domain

| # | Tên cột | Định nghĩa / công thức đang dùng trong Backend | Trạng thái | Việc cần xác minh |
|---:|---|---|---|---|
| 1 | URLLength | `max(len(raw_url)-1, 1)`; raw URL được strip, chưa thêm scheme nếu thiếu. | Sai khác trong spot-check | Trên 200 dòng đầu, công thức khớp 181/200 (90.5%). Không được khẳng định công thức này khớp CSV; cần xác định các trường hợp lệch theo scheme, slash cuối và dạng URL. |
| 2 | DomainLength | Số ký tự của hostname đã lowercase và bỏ dấu chấm cuối. | Đối chiếu cấu trúc cao | So với cột DomainLength trên các URL mẫu; xác định IDN dùng Unicode hay punycode. |
| 3 | IsDomainIP | 1 nếu phát hiện token IPv4 hợp lệ trong hostname; ngược lại 0. | Đối chiếu cấu trúc cao | Xác minh dataset có tính IPv6, IP dạng integer/hex hoặc chỉ IPv4. |
| 4 | CharContinuationRate | Backend hiện trả `None`; CSV có giá trị số (ví dụ 1.0, 0.8666667, 0.625). Paper mô tả lấy độ dài các chuỗi alphabet/digit/special-character dài nhất rồi chia cho tổng độ dài URL, nhưng phần mô tả truy xuất được chưa đủ chi tiết để tái tạo chính xác. | Sai lệch parity P0 | Không được giữ cách trả `None`. Cần xác minh cách tách chuỗi, xử lý scheme, dấu phân cách, Unicode và mẫu số bằng mã nguồn/fixtures gốc; không tự đặt công thức. |
| 5 | TLDLength | Độ dài nhãn cuối cùng của hostname, ví dụ `com`. | Đối chiếu cấu trúc cao | Kiểm tra TLD nhiều nhãn như `co.uk`: dataset lấy độ dài `uk`, `co.uk` hay suffix PSL. |
| 6 | NoOfSubDomain | `max(hostname.count('.') - 1, 0)`. | Đối chiếu cấu trúc cao | Kiểm tra cách xử lý domain gốc, www, public suffix và subdomain sâu. |
| 7 | HasObfuscation | 1 nếu URL chứa ít nhất một token percent-encoded `%XX`. | Tái tạo/heuristic | Xác minh có bao gồm @, //, IP, hex, Unicode hay chỉ percent encoding. |
| 8 | NoOfObfuscatedChar | 3 × số token `%XX`. | Tái tạo/heuristic | Xác minh dataset đếm 3 ký tự biểu diễn hay số byte/chuỗi đã decode. |
| 9 | ObfuscationRatio | `NoOfObfuscatedChar / URLLength`, làm tròn 3 chữ số. | Tái tạo/heuristic | Xác minh mẫu số và độ chính xác làm tròn. |
| 10 | NoOfLettersInURL | Đếm ký tự alphabetic trong URL sau khi bỏ scheme và tiền tố www. | Sai khác lớn trong spot-check | Trên 200 dòng đầu, khớp 34/200 (17%). Ví dụ southbankmosaics.com: Dataset=18, công thức hiện tại=19. Phải xác minh chính xác phần domain/TLD/path được giữ lại. |
| 11 | LetterRatioInURL | Số chữ cái / URLLength, làm tròn 3 chữ số. | Sai khác lớn trong spot-check | Trên 200 dòng đầu, khớp 15/200 (7.5%). Cần xác minh đồng thời tử số, mẫu số và quy tắc làm tròn. |
| 12 | NoOfDegitsInURL | Đếm ký tự số trong toàn bộ raw URL. | Đối chiếu cấu trúc cao | Kiểm tra raw URL hay chuỗi bỏ scheme/www; tên cột dataset giữ nguyên lỗi chính tả “Degits”. |
| 13 | DegitRatioInURL | Số chữ số / URLLength, làm tròn 3 chữ số. | Tái tạo/heuristic | Xác minh mẫu số và cách chuẩn hóa. |
| 14 | NoOfEqualsInURL | `raw_url.count('=')`. | Đối chiếu cấu trúc cao | Kiểm tra raw URL có được canonicalize trước khi đếm. |
| 15 | NoOfQMarkInURL | `raw_url.count('?')`. | Đối chiếu cấu trúc cao | Kiểm tra raw URL có được canonicalize trước khi đếm. |
| 16 | NoOfAmpersandInURL | `raw_url.count('&')`. | Có sai khác trong spot-check | Trên 200 dòng đầu, khớp 197/200 (98.5%); có URL chứa dấu & nhưng CSV ghi 0. Cần kiểm tra quy tắc trích xuất gốc và cách canonicalize query. |
| 17 | NoOfOtherSpecialCharsInURL | Đếm ký tự không phải chữ/số, loại trừ `=`, `?`, `&`, trên URL đã bỏ scheme và www. | Sai khác trong spot-check | Trên 200 dòng đầu, khớp 182/200 (91%). Ví dụ URL có dấu gạch nối và slash cuối cho thấy số đếm Backend cao hơn Dataset; cần xác định nhóm ký tự được tính. |
| 18 | SpacialCharRatioInURL | Số ký tự đặc biệt ở #17 / URLLength, làm tròn 3 chữ số. | Sai khác trong spot-check | Trên 200 dòng đầu, khớp 164/200 (82%). Cần giải quyết parity của NoOfOtherSpecialCharsInURL và URLLength trước. |
| 19 | IsHTTPS | 1 nếu parsed scheme là https, ngược lại 0. | Đối chiếu cấu trúc cao | URL thiếu scheme đang được giả định http; cần xác nhận cách dataset xử lý URL thiếu scheme. |

### Quy tắc chuẩn hóa URL đang có

- Trim khoảng trắng hai đầu.
- Nếu không có `scheme://`, thêm `http://` chỉ để parse.
- Hostname lowercase và bỏ dấu chấm cuối.
- Lexical count bỏ `http://`/`https://` và tiền tố `www.` ở đầu chuỗi.
- Các phép đếm khác nhau hiện dùng raw URL hoặc lexical URL không đồng nhất. Đây là rủi ro parity cần xử lý sau khi xác định chính xác quy tắc dataset.

## 4. 28 thuộc tính HTML/DOM

| # | Tên cột | Định nghĩa / công thức đang dùng trong Backend | Trạng thái | Việc cần xác minh |
|---:|---|---|---|---|
| 1 | LineOfCode | Số dòng từ `html.splitlines()`; nếu rỗng dùng 1 dòng. | Tái tạo/heuristic | Dataset đếm dòng source HTML hay DOM đã render; quy tắc newline. |
| 2 | LargestLineLength | Độ dài lớn nhất trong các dòng HTML. | Tái tạo/heuristic | Encoding, newline và source response có được giải nén/chuẩn hóa không. |
| 3 | HasTitle | 1 nếu có thẻ title với text không rỗng. | Đối chiếu cấu trúc cao | Xác minh title rỗng/whitespace và title động. |
| 4 | DomainTitleMatchScore | Tập token domain so với title; giao / số token domain. | Tái tạo/heuristic | Xác minh tokenization, domain gốc/hostname, stopwords và thang điểm gốc. |
| 5 | URLTitleMatchScore | Backend dùng token overlap: số token URL giao title / số token URL; URL text gồm hostname + path. | Sai khác với Algorithm 1 trong paper | Paper mô tả bỏ http/https, www và TLD để lấy root domain; title được split thành token; mỗi token tìm thấy trong root-domain text cộng điểm theo độ dài token trên độ dài root-domain text, rồi xóa token đã khớp. Cần triển khai đúng algorithm và kiểm tra parity trước khi dùng. |
| 6 | HasFavicon | 1 nếu có link rel chứa “icon”. | Đối chiếu cấu trúc cao | Xác minh favicon có thể là link tương đối, HTTP status hay favicon mặc định. |
| 7 | Robots | 1 nếu có meta robots hoặc robots.txt cùng origin trả 200 và body không rỗng. | Tái tạo/heuristic | Cần xác minh dataset có đo robots.txt hay chỉ meta robots; robots.txt không phải chỉ báo độ tin cậy. |
| 8 | IsResponsive | 1 nếu có meta viewport. | Tái tạo/heuristic | Xác minh dataset dùng viewport hay cách đánh giá responsive khác. |
| 9 | NoOfURLRedirect | Số redirect HTTP quan sát được trong chuỗi request thủ công. | Tái tạo/heuristic | Xác minh có tính redirect JavaScript/meta refresh, cache/CDN và redirect tự động không. |
| 10 | NoOfSelfRedirect | Số redirect có hostname trước/sau được coi là cùng site bằng phép so sánh hậu tố. | Tái tạo/heuristic | Phải dùng registered domain/PSL để tránh coi domain khác nhau là cùng site. |
| 11 | HasDescription | 1 nếu có meta description có thuộc tính content. | Đối chiếu cấu trúc cao | Xác minh content rỗng có được tính là tồn tại không. |
| 12 | NoOfPopup | Số lần regex tìm thấy `window.open(` trong raw HTML/JS. | Tái tạo/heuristic | Không bắt được popup do script bundle/runtime hoặc các API khác; xác minh định nghĩa dataset. |
| 13 | NoOfiFrame | Số thẻ iframe trong HTML tĩnh. | Đối chiếu cấu trúc cao | Xác minh có tính iframe lồng, DOM render và frame động không. |
| 14 | HasExternalFormSubmit | 1 nếu form có action trỏ tới hostname khác registered-site theo phép so sánh hiện tại. | Tái tạo/heuristic | Cần xác định empty action, relative action, form target và cùng eTLD+1. |
| 15 | HasSocialNet | 1 nếu có link href trỏ tới một trong các host social hard-code. | Tái tạo/heuristic | Danh sách social cố định có thể lỗi thời; xác minh danh sách gốc. |
| 16 | HasSubmitButton | 1 nếu có button submit, input submit hoặc button không khai báo type. | Tái tạo/heuristic | HTML button không type mặc định submit trong form nhưng không nhất thiết toàn trang; xác minh quy tắc gốc. |
| 17 | HasHiddenFields | 1 nếu có input type hidden. | Đối chiếu cấu trúc cao | Xác minh có tính hidden bằng CSS/attribute khác không. |
| 18 | HasPasswordField | 1 nếu có input type password. | Đối chiếu cấu trúc cao | Xác minh có tính input được tạo động hoặc contenteditable không. |
| 19 | Bank | 1 nếu bất kỳ từ khóa bank/banking/netbanking/online banking xuất hiện trong URL, HTML hoặc text. | Tái tạo/heuristic | False positive với báo chí/bài viết/ngân hàng hợp pháp; cần exact keyword policy. |
| 20 | Pay | 1 nếu pay/payment/checkout/billing xuất hiện trong URL, HTML hoặc text. | Tái tạo/heuristic | Từ khóa phổ biến trong thương mại điện tử hợp pháp; không thể tự kết luận phishing. |
| 21 | Crypto | 1 nếu crypto/cryptocurrency/bitcoin/ethereum/wallet xuất hiện trong URL, HTML hoặc text. | Tái tạo/heuristic | Nội dung báo chí/tài liệu crypto có thể kích hoạt; cần đối chiếu dataset. |
| 22 | HasCopyrightInfo | 1 nếu text có ©, copyright hoặc all rights reserved. | Tái tạo/heuristic | Xác minh regex/case/nguồn text gốc. |
| 23 | NoOfImage | Số thẻ img trong HTML tĩnh. | Đối chiếu cấu trúc cao | Xác minh có tính picture/source, CSS background hoặc ảnh lazy-load không. |
| 24 | NoOfCSS | Số link stylesheet + số thẻ style. | Tái tạo/heuristic | Có thể bỏ sót CSS import và đếm link stylesheet trùng. |
| 25 | NoOfJS | Số thẻ script. | Đối chiếu cấu trúc cao | Xác minh có tính script động/inline/module và tài nguyên ngoài không. |
| 26 | NoOfSelfRef | Số a/area không rỗng có hostname trống hoặc cùng hostname/site theo phép so sánh hiện tại. | Tái tạo/heuristic | Cần xác minh cùng hostname hay cùng registered domain; javascript/mailto/fragment cần quy tắc rõ. |
| 27 | NoOfEmptyRef | Số a/area thiếu href, href rỗng hoặc chỉ “#”. | Tái tạo/heuristic | Xác minh href javascript:void(0), fragment có phải empty không. |
| 28 | NoOfExternalRef | Số a/area có URL http/https và hostname bị coi là ngoài site theo phép so sánh hiện tại. | Tái tạo/heuristic | Xác minh cùng registered domain, canonicalization, subdomain, tracking links, social/CDN và cách xử lý redirect. Không dùng riêng lẻ để kết luận phishing. |

## 5. Rủi ro ưu tiên cần xử lý

### P0 – URLTitleMatchScore không theo Algorithm 1 của paper

Algorithm 1 trong bài PhiUSIIL mô tả cách tính URLTitleMatchScore dựa trên root domain (bỏ scheme, www và TLD), title.split(), điểm cơ sở 100 / độ dài root-domain text, cộng điểm theo độ dài từng token được tìm thấy rồi xóa token đã khớp. Backend hiện dùng phép giao giữa hai tập token và mẫu số là số token URL, đồng thời đưa hostname + path vào URL text. Hai cách tính không tương đương. Cần sửa sau khi có fixture xác nhận; không nên gọi công thức hiện tại là parity PhiUSIIL.

### P0 – CharContinuationRate không được trích xuất ở Backend

Đối chiếu các dòng CSV thật cho thấy thuộc tính này có giá trị khác nhau, ví dụ `https://www.southbankmosaics.com` có 1.0, `https://www.voicefmradio.co.uk` có 0.8666667 và `https://www.ooty.ind.in` có 0.625. Trong khi đó `url_feature_extractor.py` trả `None` cho mọi URL. Đây là khác biệt trực tiếp giữa feature distribution lúc train và inference. Không được kết luận rằng median imputation giải quyết được vấn đề: nó chỉ thay missing bằng median học từ train, không tái tạo thông tin của feature. Cần xác định công thức gốc trước khi sửa.

### P0 – CSV có dữ liệu, không đồng nghĩa Backend tái tạo được dữ liệu

Đã kiểm tra trực tiếp header và các dòng mẫu của `PhiUSIIL_Extended_WHOIS_DNS.csv`. Các URL mẫu xác nhận `URLLength` có vẻ khớp `len(URL)-1` (ví dụ URL dài 32 ký tự có URLLength=31; URL dài 30 có URLLength=29), `NoOfLettersInURL` khớp cách đếm chữ cái sau khi bỏ scheme và `www.` ở một số mẫu, và `TLDLength`/`NoOfSubDomain` khớp quy tắc đơn giản trên các ví dụ đã xem. Đây mới là kiểm tra mẫu nhỏ, không phải xác nhận toàn bộ 235.795 dòng.

CSV extended chứa cả dữ liệu URL, Domain, TLD, Title, label và các trường mở rộng WHOIS/DNS; không chứa HTML snapshot gốc để tái tạo chính xác 28 thuộc tính HTML/DOM. Vì vậy, parity của các thuộc tính HTML/DOM chưa thể chứng minh bằng cách tải lại trang hiện tại; cần snapshot gốc hoặc quy trình thu thập tương đương thời điểm tạo Dataset.

### P0 – NoOfExternalRef / NoOfSelfRef

Backend hiện phân loại site dựa trên hostname so khớp exact hoặc suffix. Logic này có thể không đồng nhất với ranh giới registered domain (eTLD+1). Ví dụ subdomain của cùng một website có thể bị đếm thành external hoặc ngược lại tùy chiều so sánh. Phải chuẩn hóa theo Public Suffix List nếu đó là định nghĩa được dataset sử dụng.

Không được đặt rule kiểu “external ref nhiều = phishing”. Cần đo phân phối theo nhãn và đánh giá ablation trên Validation, sau đó chỉ báo cáo Test một lần.

### P0 – Missingness của HTML/DOM

Khi tải trang lỗi hoặc content-type không phải HTML, extractor hiện trả None cả 28 thuộc tính. Pipeline imputer sẽ điền median và mô hình vẫn phát ra nhãn. Cần thêm metadata chất lượng thu thập (không đưa vào model nếu không được huấn luyện): fetch_success, http_status, content_type, final_url, redirect_count, fetch_error. Nếu dữ liệu không đủ, UI cần báo “không đủ dữ liệu để đánh giá chắc chắn”, không hiển thị kết luận chắc chắn.

### P1 – Định nghĩa feature không đồng nhất

Các phép đếm URL đang dùng raw URL và lexical URL không nhất quán. Cần định nghĩa một hàm canonicalization có version và chỉ thay đổi sau khi đã chứng minh parity/huấn luyện lại.

### P1 – Thu thập HTML tĩnh

BeautifulSoup chỉ đọc HTML response, không thực thi JavaScript. Các trang SPA có thể tạo form, liên kết, iframe và nội dung sau khi render; các feature HTML sẽ thiếu. Không tự động giả định missing bằng 0.

### P1 – Keyword flags

Bank, Pay, Crypto và HasSocialNet là tín hiệu ngữ cảnh, không phải dấu hiệu độc lập. Website hợp pháp có thể chứa tất cả các từ khóa này.

## 6. Kế hoạch kiểm chứng parity (không dùng Test để chỉnh công thức)

1. Chọn một tập con có URL gốc và 47 feature columns từ CSV, phân tầng theo label và loại website. Ưu tiên xử lý `CharContinuationRate` trước vì Backend hiện đang bỏ mất giá trị Dataset có sẵn.
2. Chạy extractor đúng snapshot/HTML có thể tái tạo (nếu dataset có lưu HTML hoặc nguồn thu thập ban đầu).
3. So sánh từng cột: exact match rate cho số nguyên/boolean; MAE, median absolute error và phân phối cho số thực.
4. Với feature không thể tái tạo vì thiếu HTML snapshot hoặc thời điểm thu thập, đánh dấu “không thể xác minh từ CSV hiện có”; không suy diễn công thức gốc từ tên cột.
5. Đóng băng schema và công thức thành version; thêm unit tests với URL/HTML fixture.
6. Chỉ sau đó mới huấn luyện lại trên cùng định nghĩa feature.

## 7. Bộ kiểm thử biên tối thiểu

- URL thiếu scheme; URL có www; hostname nhiều subdomain; public suffix nhiều nhãn (co.uk); IDN/punycode; IPv4/IPv6; port; query có nhiều dấu = & ?; percent-encoding hợp lệ/không hợp lệ.
- HTML có title/description rỗng; favicon tương đối; form action tương đối/absolute/external; href rỗng/#/mailto/javascript; subdomain cùng registered domain; external link; iframe; script; CSS; robots.txt 200/404/redirect; trang non-HTML; timeout; redirect loop.
- Kiểm tra an toàn fetch: chặn loopback, private, link-local và địa chỉ sau mỗi redirect; không chỉ kiểm tra hostname đầu vào.

## 8. Tiêu chí chấp nhận trước khi dùng production

- Tên cột và thứ tự khớp chính xác manifest 47/66.
- Mọi công thức được gắn nguồn: paper/dataset implementation, hoặc “reimplementation heuristic”.
- Không có implicit conversion lỗi kiểu dữ liệu; missingness được báo cáo riêng.
- Unit tests cho các trường hợp biên và regression fixtures.
- Có kiểm thử độc lập website hợp pháp/phishing; báo cáo FPR, FNR, Precision, Recall, F1 và PR-AUC.
- SHAP chỉ giải thích mô hình; không được trình bày như quan hệ nhân quả hay bằng chứng xác thực website.


## 9. Đối chiếu bổ sung với bài báo PhiUSIIL

- Bài báo mô tả CharContinuationRate ở mức khái niệm: tổng độ dài các chuỗi alphabet/digit/special-character dài nhất chia cho tổng độ dài URL. Phần mô tả truy xuất được không đưa ra pseudocode đủ chi tiết về cách xác định chuỗi, chuẩn hóa scheme hoặc mẫu số; do đó chưa đủ căn cứ để tự viết một công thức thay thế.
- Algorithm 1 trong bài báo đưa ra quy trình cụ thể cho URLTitleMatchScore. Backend hiện tại dùng token-set overlap nên không tương đương algorithm này.
- DomainTitleMatchScore: trong phần bài báo truy xuất được chưa tìm thấy algorithm tương ứng đủ chi tiết; giữ trạng thái heuristic cho đến khi có nguồn/implementation xác nhận.

Nguồn tham khảo: Prasad & Chandra, “PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning”, Computers & Security 136 (2024), 103545. Bản nội dung truy xuất: https://www.scribd.com/document/1046276748/PhiUSIIL-ResearchPaper. Metadata dataset chính thức: https://archive.ics.uci.edu/dataset/967/phiusiil%2Bphishing%2Burl%2Bwebsite.


## 10. Kết quả spot-check thực nghiệm 200 dòng đầu CSV

Đã so sánh công thức URL hiện tại trong Backend với 200 dòng đầu tiên (sau header) của PhiUSIIL_Extended_WHOIS_DNS.csv. Đây là spot-check tuần tự, chưa phải mẫu ngẫu nhiên/đại diện toàn bộ Dataset. Kết quả exact match:

| Feature | Exact match | Tỷ lệ |
|---|---:|---:|
| DomainLength | 200/200 | 100% |
| IsDomainIP | 200/200 | 100% |
| TLDLength | 200/200 | 100% |
| NoOfSubDomain | 200/200 | 100% |
| HasObfuscation | 200/200 | 100% |
| NoOfObfuscatedChar | 200/200 | 100% |
| NoOfDegitsInURL | 200/200 | 100% |
| NoOfEqualsInURL | 200/200 | 100% |
| NoOfQMarkInURL | 200/200 | 100% |
| IsHTTPS | 200/200 | 100% |
| URLLength | 181/200 | 90.5% |
| ObfuscationRatio | 199/200 | 99.5% |
| NoOfAmpersandInURL | 197/200 | 98.5% |
| DegitRatioInURL | 188/200 | 94.0% |
| NoOfOtherSpecialCharsInURL | 182/200 | 91.0% |
| SpacialCharRatioInURL | 164/200 | 82.0% |
| NoOfLettersInURL | 34/200 | 17.0% |
| LetterRatioInURL | 15/200 | 7.5% |

CharContinuationRate chưa được so sánh vì Backend chưa có công thức. Tỷ lệ trên được tính bằng cách chạy lại các phép đếm/công thức hiện tại trên chuỗi URL và đối chiếu giá trị CSV; các trường hợp sai khác cần được phân tích theo từng loại URL trước khi sửa. Không ngoại suy các tỷ lệ này ra toàn bộ 235.795 dòng.

## Task 01 — Kiểm định toàn bộ URL trên phiên bản 9b51329

Chạy `python backend/scripts/audit_feature_parity.py` từ thư mục gốc.
Kiểm thử bằng `python -m unittest discover -s tests`. Các tệp đầu ra chuyển từ
`PhishShield_Week4_Model_Training_V2_Results/feature_parity` sang
[results/audit](../results/audit). CSV trong Git dùng LF. Khi đổi LF sang CRLF,
SHA-256 trùng với báo cáo huấn luyện V2. Không sửa CSV đầu vào.

Đã đọc 235.795 dòng, gồm 100.945 mẫu phishing (0) và 134.850 mẫu hợp pháp (1).
Không có lỗi phân tích URL. Dùng kết quả này thay cho ước lượng 200 dòng ở trên.

| Đặc trưng | Khớp toàn bộ | Phishing | Hợp pháp |
|---|---:|---:|---:|
| URLLength | 79,37% | 51,81% | 100% |
| NoOfLettersInURL | 26,73% | 62,43% | 0% |
| LetterRatioInURL | 6,33% | 14,79% | 0% |
| CharContinuationRate | Chưa tính được | — | — |

[Chi tiết 19 cột](../results/audit/url_feature_parity.csv). Với mỗi nhóm,
`exact_rate` là tỷ lệ bằng nhau tuyệt đối trên các cặp số hữu hạn, `mae` là
sai số tuyệt đối trung bình. `within` đếm sai số ≤ 1e-8. `mismatches` đếm
sai số lớn hơn ngưỡng này. Hai cột missing đếm riêng từng phía, có thể trùng.
Khi không có cặp hợp lệ, để trống tỷ lệ và MAE. Tệp mismatches chứa tối đa
10 ví dụ đầu mỗi cột, đánh số bản ghi từ 1 sau tiêu đề, không lưu URL.

Ưu tiên kiểm tra cách chuẩn hóa chuỗi và đếm chữ cái. Không dùng nhãn để
chọn công thức. Chênh lệch theo lớp chưa chứng minh nguyên nhân dự đoán sai.
Do đã xem thống kê toàn bộ dữ liệu, cần tập độc lập để đánh giá cuối cùng.

Hai cột so khớp tiêu đề trong CSV có miền quan sát 0–100, trong khi
`_match_score` trả 0–1. Cần kiểm tra cả công thức và đơn vị ở Task 02.

## Task 02 — Kiểm định 28 cột HTML/DOM trên 235.795 bản ghi

Chạy `python backend/scripts/audit_html_features.py` tại thư mục gốc, sau đó
`python -m unittest discover -s tests`. Không gọi website hoặc nạp mô hình.
[Số liệu](../results/audit/html_feature_statistics.csv) gồm 28 cột × 3 nhóm
(toàn bộ, 0 phishing, 1 hợp pháp). Không thiếu giá trị số ở 28 cột.
Biểu đồ dùng tỷ lệ giá trị dương, không thể hiện mức đóng góp vào dự đoán.

![Tỷ lệ theo nhãn](../results/audit/html_feature_distribution.png)

### Ba loại liên kết

| Cột | Phishing bằng 0 | Hợp pháp bằng 0 | Trung vị 0 / 1 | P95 0 / 1 |
|---|---:|---:|---:|---:|
| NoOfExternalRef | 55.260 | 450 | 0 / 46 | 4 / 272 |
| NoOfSelfRef | 79.278 | 5.067 | 0 / 76 | 2 / 329 |
| NoOfEmptyRef | 98.181 | 65.168 | 0 / 1 | 0 / 15 |

[Phân bố theo khoảng](../results/audit/html_reference_bins.csv) và
[tổ hợp liên kết](../results/audit/html_reference_patterns.csv) dùng mẫu số
lần lượt là từng cột hợp lệ và các hàng đủ ba cột. True nghĩa là có ít nhất
một liên kết loại đó. Cả ba bằng 0 ở 50.747/100.945 mẫu phishing và
39/134.850 mẫu hợp pháp. Dữ liệu có chênh lệch lớn theo nhãn. Cần so sánh
bỏ riêng NoOfExternalRef với bỏ cả ba trong Task 08 vì các cột còn lại cũng
phân tách hai lớp. Chưa thể quy nguyên nhân cảnh báo sai cho một cột.

### Khả năng tái tạo

Trạng thái trong bảng thống kê đánh giá bằng chứng có trong CSV, độc lập với
mức độ hợp lý của công thức Backend ở bảng mô tả bên trên.

- **Approximate (1)**. HasTitle có thể ước lượng từ Title. Có 32.719 chuỗi
  “0”, trong đó 5 dòng có HasTitle = 1. Không tự động chuyển mọi “0” thành rỗng.
- **Heuristic (2)**. [Đối chiếu điểm tiêu đề](../results/audit/html_title_comparison.csv)
  dùng URL và Title đã lưu, giữ nguyên chuỗi “0”. So sánh với sai số tuyệt đối
  tối đa 1e-8. Nhân điểm Backend với 100 giảm MAE DomainTitleMatchScore từ
  49,99 xuống 35,94 và URLTitleMatchScore từ 51,98 xuống 37,61. Số cặp khớp
  vẫn là 92.355 và 84.964. Không khớp cặp nào trong 122.094 và 128.609 dòng
  tương ứng có điểm CSV dương. Cần kiểm tra cả cách tạo Title và tách từ.
  Không áp dụng phép nhân đơn lẻ vào Backend.
- **Unavailable (25)**. Chưa có đủ bằng chứng tái tạo từ CSV. Cần HTML gốc
  cho 22 cột, HTML cùng phản hồi robots.txt cho Robots và lịch sử HTTP cho
  hai cột chuyển hướng. Hai cột này chỉ có 0/1 trong CSV, còn Backend trả số
  lần. Chưa thể kết luận tác giả dùng biến nhị phân chỉ từ miền quan sát.
- **Verified (0)**. Chưa xác nhận công thức gốc cho bất kỳ cột nào.

Giữ nguyên mô hình và công thức phục vụ đối chứng. Khi có snapshot cùng thời
điểm gán nhãn, kiểm tra lại các quy tắc đếm trên chính dữ liệu đó.
