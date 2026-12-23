# imagtac-lab

Mô hình đồ chơi exact (mọi số là `Fraction`, thư viện chuẩn thuần) về
**xúc giác tưởng tượng từ hình học thị giác**: khi một policy suy ra tín
hiệu xúc giác giả từ hình học vật thể/tư thế thay vì cảm biến thật, phần
nào của bài toán kẹp nắm nó giải được, và phần nào nằm ngoài hình học
theo cấu trúc.

Lấy cảm hứng từ abstract của *4DTac: Imagining Touch from Visual
Geometry for Contact-Rich Manipulation* (arXiv:2612.36281, nộp
22/12/2026). Lab này **không tái lập** hệ thống, renderer, nhiệm vụ hay
số liệu của tác giả (UniVTAC 78,8% → 82,8%, Code-as-Policies 64,0% →
97,4%, UR5 thật zero-shot 63,3% → 73,3% là khẳng định của tác giả). Mọi
mô hình dưới đây do lab tự định nghĩa tường minh để đếm được toàn bộ.

## Mô hình

Kẹp hai ngón song song, một mặt cắt: vật bề rộng thật `w`, tâm lệch `e`
so với tâm kẹp; policy ra lệnh độ mở, tương đương độ ép `s = w − độ mở`.
Độ xuyên hai ngón là `s/2 ∓ e`; lực pháp tuyến mỗi ngón `k·max(p, 0)`.
Kẹp thành công khi cả hai ngón chạm (`s > 2|e|`), ma sát giữ tải tiếp
tuyến `μ·(N_trái + N_phải) ≥ W`, và không ngón nào xuyên quá ngưỡng
hỏng `p_damage`. Cảnh chuẩn: `p_damage = 1`, `μ = 1/2`, `k = 10`,
`W = 4` (ma sát cần `s ≥ 4/5`).

Bốn policy chỉ khác nhau ở điều chúng biết khi chọn `s`: **fixed**
(độ ép/độ mở cố định, vòng hở), **imagined** (hình học ước lượng
`e_hat`, `w_hat` từ camera + vật lý danh định; hai biến thể: nhắm độ
xuyên tối thiểu `p_star`, hoặc chọn giữa cửa sổ khả thi ước lượng),
**oracle** (xúc giác thật: biết `e, w, μ, k, W`), **no-contact**.

## Phát hiện chính

1. **Lệch tâm không tốn ngân sách ma sát, nó tốn biên.** Khi cả hai ngón
   đã chạm, `N_trái + N_phải = k·s` đúng bằng, không phụ thuộc `e`:
   tổng ma sát chỉ do độ ép quyết định. Cái `e` ăn là hai biên còn lại —
   cửa sổ độ ép khả thi rộng 1,200 ở `e = 0`, còn 0,700 ở `|e| = 1/4`,
   0,200 ở `|e| = 0,45` và rỗng từ `|e| ≥ 1/2`. Ma sát thấp thu hẹp
   thêm từ phía kia: `μ = 3/10` thì `|e|` tối đa còn 1/3, `μ = 1/5`
   chỉ còn đúng một độ ép khả thi (`s = 2`) tại `e = 0`. Tín hiệu xúc
   giác giả đọc hình học tốt nhất cũng chỉ giúp policy *ở trong* cửa sổ
   này; cửa sổ rỗng thì không policy nào cứu được.
2. **Ma sát, độ cứng và tải không nằm trong hình học.** Census 48 ô
   `(μ, k, W)` với hình học hoàn hảo tuyệt đối: tín hiệu xúc giác giả
   giống hệt nhau ở mọi ô, nhưng thành công chỉ 50,00%, trượt 50,00%.
   Hệ số an toàn mua lại một phần: ép gấp 1,75 lần mức vừa đủ cho `μ`
   danh định nâng thành công 60,00% → 80,00% trên lưới `μ`, nhưng hệ số
   2,00 là **hỏng 100%** — vách đá, không phải đường cong trơn. Đây là
   giới hạn nhận dạng, không phải giới hạn độ phân giải renderer.
3. **Sai số ước lượng không đối xứng và không đơn điệu.** Với policy
   `p_star = 1/2`, `e` thật `= 1/4`: ước lượng lệch *thêm* về phía xa
   tâm (delta dương) là hỏng ngay từ delta `= +1/8`; ước lượng lệch về
   phía tâm, kể cả lật dấu hẳn (delta `= −1/2`, `e_hat = −1/4`), vẫn
   thành công — vì policy chỉ nhìn `|e_hat|`. Sai số bề rộng truyền
   1:1 vào độ ép: đánh giá thấp bề rộng là ép quá tay (hỏng từ
   `dw = +1/8`), đánh giá cao là trượt (`dw = −3/4`). Census lưới
   175 ô (lệch tâm × sai số tư thế × sai số bề rộng): policy `p_star`
   thành công 58,29% (hỏng 38,86%), policy giữa-cửa-sổ 80,57% (hỏng
   10,29%) — *cách dùng* tín hiệu quan trọng không kém tín hiệu.
4. **Giá trị của imagined touch nằm ở thích ứng theo cảnh, không ở độ
   ép.** Một bề rộng cố định, độ ép cố định chỉnh tốt nhất (`s = 9/10`)
   đạt 88,24% — **bằng đúng oracle**, vì tổng ma sát không phụ thuộc
   lệch tâm. Nhưng độ mở cố định trên bề rộng 3–5 sụp còn 32,03%
   (hỏng 65,36%): độ ép trôi 1:1 theo bề rộng vật. Imagined touch
   (giữa-cửa-sổ) giữ 88,24% khi hình học đúng, và suy giảm theo sai số:
   nhiễu tư thế `|delta| = 1/4` còn 64,71%, sai số bề rộng `|dw| = 1/2`
   còn 17,65%, `|dw| = 5/8` còn 0%. Bài học cho việc báo cáo: so với
   baseline độ mở cố định và so với độ ép cố định là hai khẳng định
   khác nhau.
5. **Đóng nhiều bước bằng phản hồi tưởng tượng không sửa được thiên
   lệch.** Render lại từ cùng một ước lượng hình học thì sai số hệ thống
   `b` sống nguyên qua mọi bước: bias `+1/4` hỏng ở cả 1, 2, 4, 8, 16
   bước; bias `−1/4` trượt ở mọi bước. Phản hồi xúc giác thật đo độ
   xuyên thật nên dư lượng co theo bước: hỏng ở 1 bước, thành công từ
   2 bước. Số bước đóng chỉ mua được độ mịn, không mua được tính đúng
   của hình học — muốn sửa bias phải có nguồn thông tin khác (quan sát
   lại từ góc khác, trượt thật, lực thật).
6. **Lượng tử hoá tín hiệu chỉ cắn khi cửa sổ hẹp; bão hoà patch cắn
   đúng chỗ nguy hiểm.** Lượng tử hoá tư thế tới `q = 1/2` không đổi
   thành công 96,92% ở `μ = 1/2`, nhưng ở `μ = 3/10` (cửa sổ hẹp) nó
   kéo 63,08% → 32,31%, chủ yếu thành trượt. Lượng tử hoá bề rộng
   `q = 1/2` vẫn 100%, `q = 1` còn 91,09%. Trong khi đó tỉ số áp suất
   `p_max/p_min` ở `s = 6/5` đi từ 1,00 (`e = 0`) tới 5,00 (`|e| =
   0,40`) và patch tiếp xúc bão hoà từ `|e| = 0,40` — tín hiệu ngừng
   báo độ xuyên sâu hơn đúng lúc nguy cơ hỏng tăng.

## Chạy

```bash
python3 -m unittest discover -s tests   # 18 test
python3 -m benchmarks.bench             # 8 bảng exact
```

## English summary

Exact toy models (all `Fraction`, standard library only) of imagined
touch from visual geometry, inspired by the 4DTac abstract
(arXiv:2612.36281) without reproducing its system or numbers. In a
two-finger grasp, centre offset does not spend the friction budget
(total normal force is exactly k·s once both fingers touch); it eats
the contact and crush margins, and the feasible squeeze window is
empty beyond |e| = 1/2 in the canonical scene. Friction, stiffness and
load are not in the geometry: a 48-cell census with perfect geometry
and an identical pseudo-tactile signal in every cell still slips 50%
of the time, and a 2x safety factor turns slip into 100% crush.
Estimation error is asymmetric (overestimating |e| crushes,
underestimating toward centre is free), width error passes into
squeeze one-for-one, and how the signal is used matters as much as the
signal (58.29% vs 80.57% on a 175-cell error census). A tuned fixed
squeeze matches the tactile oracle at one object width (88.24%); a
fixed aperture across widths collapses to 32.03%, which is where
imagined touch earns its keep — until width error reaches 5/8, where
it succeeds 0%. Multi-step closing with imagined feedback never
corrects a biased geometry estimate, and signal quantization only
bites when the feasible window is narrow.

## Giấy phép

MIT.
