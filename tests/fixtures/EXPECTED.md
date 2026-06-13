# Golden expectations for fixtures

Hand-authored reference for tuning the analyzer prompt. Generative output
won't match exactly — use this to eyeball whether the brain is finding the
right gaps and (just as important) NOT flagging slips. If the analyzer
misses a "should surface" or flags a "should NOT," tune
`src/translator/analyze/prompt.py`.

## 01_landlord.txt
**Should surface:** tenant→租客 (zūkè), notice→通知 (tōngzhī), rent→房租 (fángzū),
"increase rent"→涨房租 (zhǎng fángzū, collocation), "move out"→搬走 (bānzǒu),
building→楼/栋 (lóu; measure word 栋 dòng), "maintenance cost"→维修费 (wéixiūfèi),
plumbing→水管 (shuǐguǎn), repair→修理 (xiūlǐ).
**Should NOT (slips / fine as-is):** none basic here; "late" maps to 逾期/迟,
acceptable to surface as collocation.

## 02_daily_errands.txt
**Should surface:** "grocery store"→超市 (chāoshì), "reusable bag"→购物袋/环保袋
(huánbǎodài), "stuck in traffic"→堵车 (dǔchē, collocation — note he half-knew 堵),
package→包裹 (bāoguǒ), annoyed→烦 (fán) / 恼火 (nǎohuǒ).
**Should NOT:** "pay 五毛" — 付 is borderline; surfacing 付钱 is OK but low value.
Numbers (五毛) are NOT gaps.

## 03_feelings.txt
**Should surface:** overwhelmed→不知所措 (bùzhīsuǒcuò) / 招架不住, stress→压力 (yālì),
guilty→内疚 (nèijiù), "push me"→催 (cuī), "set boundaries"→划清界限 / 设定界限
(idiom/collocation), "burned out"→心力交瘁 (xīnlìjiāocuì) / 累垮了.
**Should NOT (slips):** manager→经理 and "take a break"→休息 are likely known —
flag only if you want; prefer the richer 喘口气 (chuǎnkǒuqì) for "take a break".

## 04_restaurant.txt
**Should surface:** "order dishes"→点菜 (diǎncài, collocation), bottle→瓶 (píng,
MEASURE WORD), restaurant→餐厅 (cāntīng), service→服务 (fúwù), dumpling→饺子
(jiǎozi), "sold out"→卖完了 (màiwánle, collocation), "split the bill"→AA制 / 分账
(fēnzhàng).
**Should NOT (slips — this fixture tests conservatism):** "two 个"→两 (liǎng) is a
SLIP, skip. expensive→贵 (guì) is beginner, skip. These two being absent is the
signal that the slip-vs-gap rule is working.
