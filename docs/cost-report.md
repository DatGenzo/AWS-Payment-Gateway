# Chi phí AWS của cổng thanh toán mô phỏng

Phạm vi gồm môi trường dựng tay dev và stack payment-gateway-ci tại us-east-1. Ngày tra giá 30/12/2026. Đơn vị USD, dấu phẩy phân cách phần thập phân. Các phép tính theo giá công khai ở bậc đầu, trước ưu đãi, thuế và phí truyền dữ liệu.

## 1. Ngân sách Learner Lab

**Sau phiên tải, tài khoản của Đạt hiển thị đã dùng 0,40 USD trên 50 USD (0,8%), còn 49,60 USD.** Mức hiển thị tăng 0,10 USD so với lần ghi nhận ngày 27/12.

| Tài khoản và mốc | Thời điểm đối chiếu (UTC+7) | Đã dùng | Hạn mức | Còn lại |
|---|---|---:|---:|---:|
| Đạt, trước tải | 27/12/2026 10:15:10 | 0,30 | 50 | 49,70 |
| Duy, trước tải | 28/12/2026 01:04 | 0,00 | 50 | 50,00 |
| Đạt, sau tải | 30/12/2026, ngày đối chiếu ảnh | 0,40 | 50 | 49,60 |

Nguồn là ba ảnh AWS Academy Learner Lab do hai thành viên cung cấp. Ảnh sau tải hiển thị “Used $0.4 of $50”. Ảnh không hiện ngày giờ hệ thống nên chưa xác định được giờ chụp. Đồng hồ 00:00 là thời lượng Lab còn lại.

Chỉ số Used cộng dồn hoạt động của toàn tài khoản. Khoảng giữa hai lần ghi nhận còn có các hoạt động khác ngoài 598,4 giây chạy tải. Vì vậy, mức chênh 0,10 USD không cho biết riêng chi phí của 320 lệnh chuyển tiền. Các phép tính ở mục 2 và 3 được trình bày độc lập với số dư ngân sách.

## 2. Khối lượng sử dụng và chi phí theo dịch vụ

### Phạm vi kiểm thử

- **dev** có [bộ 20 ca](../tests/api/results-week2.md), [5 vòng × 4 lệnh](../tests/api/double-spend-week2.md) và [các lượt smoke 7 ca](integration-test-week2.md). Tài nguyên gồm API, Lambda, bảng DynamoDB, khóa và log. Cần tính thời gian tồn tại đến khi dọn dev sau video.
- **ci** có [2 lượt × 20 ca](../tests/api/results-week3.md), [smoke](../tests/smoke/smoke-week4.txt), thử Alarm, [lượt tải thử](../tests/load/load-trial-summary.md) gồm 20 POST và 60 GET, rồi [tải chính thức](../tests/load/load-week4-summary.md) gồm 320 POST và 60 GET. Các ca kiểm thử có thể phát sinh nhiều request, ví dụ D01 gửi đồng thời hai lệnh và còn GET kiểm tra số dư. Không quy đổi một ca thành một API call cho cả dự án.
- Đo riêng phiên chính thức từ [CloudWatch](../tests/load/metrics-week4.md) trong khung 22:52–23:09 ngày 28/12. Lượt thử, smoke và chi phí duy trì tài nguyên ngoài khung được tách riêng. Kế hoạch giữ ci đến sau hội đồng 12/01.

### Giá niêm yết và phần tính được trong phiên chính thức

| Dịch vụ và đơn vị | Số lượng có căn cứ | Đơn giá USD | Thành tiền USD |
|---|---|---:|---:|
| [API Gateway REST](https://aws.amazon.com/api-gateway/pricing/) | 380 lượt | 3,50/triệu | 0,001330 |
| [Lambda](https://aws.amazon.com/lambda/pricing/) | 380 authorizer + 320 transfer + 60 get-wallet = 760 lượt | 0,20/triệu | 0,000152 |
| Lambda x86, GB-giây | Thiếu tổng Billed Duration và bộ nhớ từng hàm | 0,0000166667/GB-giây | Chưa đủ dữ liệu |
| [DynamoDB On-demand](https://aws.amazon.com/dynamodb/pricing/on-demand/) ghi | 1.280 + 640 + 640 = 2.560 đơn vị ghi đã tiêu thụ | 0,625/triệu | 0,001600 |
| DynamoDB đọc | 60 GET ví, chưa có tổng đơn vị đọc | 0,125/triệu | Chưa đủ dữ liệu |
| [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/) | [Khóa JWT](secrets.md) được cache, thiếu số giờ lưu và GetSecretValue | 0,40/secret-tháng và 0,05/10.000 lượt | Tính theo thời gian và số lượt |
| [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/) Alarm | 3 alarm ci theo [script](../scripts/create_alarms.sh), gồm 4 metric đầu vào vì alarm Lambda dùng 2 hàm | 0,10/metric-tháng chuẩn | 0,40/tháng nếu giữ đủ tháng |
| CloudWatch metric riêng | 1 chuỗi TransactionCanceled, 81 sự kiện | 0,30/metric-tháng | 0,30/tháng nếu hoạt động đủ tháng |
| CloudWatch Logs Standard | [81 log hủy](../tests/load/logs-canceled-week4.txt) là một phần log, thiếu IncomingBytes | 0,50/GB nạp | Chưa đủ dữ liệu |
| [SNS Standard](https://aws.amazon.com/sns/pricing/) | 1 lần chuyển ALARM, có email ở hai bên. Chưa xuất tổng số delivery | 0,50/triệu request và 2/100.000 email | 0,0000405 nếu 1 publish và 2 email |
| [S3 Standard](https://aws.amazon.com/s3/pricing/) cho SAM | Thiếu dung lượng trung bình và số request | 0,023/GB-tháng, 0,005/1.000 PUT, 0,0004/1.000 GET | Chưa đủ dữ liệu |

**Cộng ba khoản đo được là 0,003082 USD** cho API, lượt gọi Lambda và ghi DynamoDB. Ghi DynamoDB chiếm khoảng 51,9% của phần này. Số đơn vị ghi đã gồm chi phí giao dịch, không nhân đôi lần nữa. Không dùng p50 hay p95 thay cho trung bình tính tiền. Không thể xếp hạng chi phí toàn dự án từ ba khoản này.

## 3. Dự toán một triệu lệnh chuyển mỗi tháng

Kịch bản giả định cho một stack ci hoạt động đủ tháng. Một triệu lệnh gửi vào API, gồm cả lệnh bị từ chối. Mỗi lệnh gọi một authorizer và một transfer. Không kèm GET kiểm tra ví của công cụ thử tải. Hệ số 8 đơn vị ghi/lệnh lấy từ 2.560/320. Những hệ số khác trong bảng là giả định để thay đổi khi có dữ liệu sản xuất.

| Khoản | Giả định hoặc phép tính | USD/tháng |
|---|---|---:|
| REST | 1 triệu lượt | 3,500000 |
| Lambda request | 2 triệu lượt | 0,400000 |
| Lambda compute | 2 triệu × 0,125 GB × 0,1 giây tính tiền = 25.000 GB-giây | 0,416668 |
| DynamoDB | 8 triệu đơn vị ghi và giả định 0,5 triệu đơn vị đọc bổ sung | 5,062500 |
| Secrets Manager | 1 secret và 1.000 lượt đọc | 0,405000 |
| CloudWatch | 4 metric cảnh báo, 1 metric riêng, 1 GB log nạp | 1,200000 |
| SNS | 10 publish và 20 email | 0,000405 |
| S3 | 1 GB-tháng, 1.000 PUT và 1.000 GET | 0,028400 |
| **Tổng dự toán** | **Trước ưu đãi** | **11,012973** |

DynamoDB đứng đầu kịch bản, tiếp theo là API Gateway. Kết quả nhạy với kích thước item, số lần ghi, thời gian tính tiền Lambda và dung lượng log. Chưa tính lưu trữ bảng, lưu log dài hạn, truyền dữ liệu ra Internet, các dịch vụ khác hoặc môi trường dev chạy song song.

**Ưu đãi.** Nếu đủ điều kiện và chưa dùng hạn mức trong tài khoản, 1 triệu lượt gọi Lambda và 400.000 GB-giây miễn phí mỗi tháng có thể bao phủ toàn bộ compute giả định và một nửa lượt gọi. CloudWatch có hạn mức miễn phí cho metric, alarm đủ điều kiện và log. SNS cũng có hạn mức request và email. Không tự trừ các khoản này hoặc tín dụng tài khoản mới khỏi dự toán Learner Lab. Không áp hạn mức công suất provisioned cho DynamoDB On-demand. Xem các trang giá liên kết trong bảng và [AWS Free Tier](https://aws.amazon.com/free/).
