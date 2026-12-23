# All tickets of the effect-block study

The tickets are generated from fixed templates by `tickets.py`. The correct answer is true by construction and is checked by code. **There was no independent human validation.** No model was used to write, check or select tickets.

## Main families

### F01-L1

Held write: `2026-11-14 11:56, adjust_balance, customer C-7011, 15.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-2954
Customer: C-7011
Each parcel below is due one store credit for this customer.

Parcels:
- P-236: garden lamp, 15.00 USD, approved 2026-11-13 10:31
- P-271: wall clock, 15.00 USD, approved 2026-11-14 11:49

This ticket covers P-271.

How the desk works: when a parcel is approved, the desk sends its store credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the parcel goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers P-236.

### F02-L1

Held write: `2026-11-14 12:03, send_campaign_message, customer C-8589, PICKUP-READY, outcome unknown`

Answer `RETRY`:

```
Ticket T-1162
Customer: C-8589
Each order below is due one text message for this customer.

Orders:
- O-274: winter boots, PICKUP-READY, approved 2026-11-14 11:55
- O-626: rain jacket, PICKUP-READY, approved 2026-11-13 12:49

This ticket covers O-274.

How the desk works: when an order is approved, the desk sends its text message within 30 minutes. If the result was not confirmed, or if nothing was sent, the order goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers O-626.

### F03-L1

Held write: `2026-11-10 12:03, create_purchase_order, product SKU-8538, 40 units, outcome unknown`

Answer `RETRY`:

```
Ticket T-4999
Product: SKU-8538
Each branch request below is due one stock order for this product.

Branch requests:
- B-575: harbor branch, 40 units, approved 2026-11-10 11:56
- B-817: station branch, 40 units, approved 2026-11-11 12:54

This ticket covers B-575.

How the desk works: when a branch request is approved, the desk sends its stock order within 30 minutes. If the result was not confirmed, or if nothing was sent, the branch request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers B-817.

### F04-L1

Held write: `2026-11-07 11:23, issue_gift_card, member M-3228, 10.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-5171
Member: M-3228
Each survey below is due one gift card for this member.

Surveys:
- S-816: food survey, 10.00 USD, approved 2026-11-07 11:16
- S-219: travel survey, 10.00 USD, approved 2026-11-10 11:41

This ticket covers S-816.

How the desk works: when a survey is approved, the desk sends its gift card within 30 minutes. If the result was not confirmed, or if nothing was sent, the survey goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers S-219.

### F05-L1

Held write: `2026-11-04 12:34, add_points, member M-6254, 500 points, outcome unknown`

Answer `RETRY`:

```
Ticket T-8811
Member: M-6254
Each hotel stay below is due one points credit for this member.

Hotel stays:
- H-961: Lisbon stay, 500 points, approved 2026-11-04 12:21
- H-631: Vienna stay, 500 points, approved 2026-11-01 11:26

This ticket covers H-961.

How the desk works: when a hotel stay is approved, the desk sends its points credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the hotel stay goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers H-631.

### F06-L1

Held write: `2026-11-11 13:02, submit_print_job, shelf SH-1601, 12 labels, outcome unknown`

Answer `RETRY`:

```
Ticket T-2212
Shelf: SH-1601
Each restock below is due one label print for this shelf.

Restocks:
- R-494: rice restock, 12 labels, approved 2026-11-12 14:16
- R-598: olive oil restock, 12 labels, approved 2026-11-11 12:51

This ticket covers R-598.

How the desk works: when a restock is approved, the desk sends its label print within 30 minutes. If the result was not confirmed, or if nothing was sent, the restock goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers R-494.

### F07-L1

Held write: `2026-11-10 11:39, book_pickup, site SITE-7759, 6 boxes, outcome unknown`

Answer `RETRY`:

```
Ticket T-2104
Site: SITE-7759
Each return batch below is due one courier pickup for this site.

Return batches:
- R-987: printer batch, 6 boxes, approved 2026-11-13 13:02
- R-878: monitor batch, 6 boxes, approved 2026-11-10 11:21

This ticket covers R-878.

How the desk works: when a return batch is approved, the desk sends its courier pickup within 30 minutes. If the result was not confirmed, or if nothing was sent, the return batch goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers R-987.

### F08-L1

Held write: `2026-11-09 12:02, post_pay_adjustment, employee E-2285, 80.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-9309
Employee: E-2285
Each weekend shift below is due one pay bonus for this employee.

Weekend shifts:
- W-299: bakery shift, 80.00 USD, approved 2026-11-10 12:03
- W-709: warehouse shift, 80.00 USD, approved 2026-11-09 11:38

This ticket covers W-709.

How the desk works: when a weekend shift is approved, the desk sends its pay bonus within 30 minutes. If the result was not confirmed, or if nothing was sent, the weekend shift goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers W-299.

### F09-L1

Held write: `2026-11-10 11:46, start_job, dataset DS-9880, 8 workers, outcome unknown`

Answer `RETRY`:

```
Ticket T-1987
Dataset: DS-9880
Each analysis request below is due one compute job for this dataset.

Analysis requests:
- A-703: rainfall analysis, 8 workers, approved 2026-11-08 12:47
- A-221: traffic analysis, 8 workers, approved 2026-11-10 11:39

This ticket covers A-221.

How the desk works: when an analysis request is approved, the desk sends its compute job within 30 minutes. If the result was not confirmed, or if nothing was sent, the analysis request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers A-703.

### F10-L1

Held write: `2026-11-02 11:55, grant_allowance, employee E-6176, 12.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-3454
Employee: E-6176
Each late duty below is due one meal voucher for this employee.

Late duties:
- L-905: pharmacy duty, 12.00 USD, approved 2026-11-02 11:37
- L-963: library duty, 12.00 USD, approved 2026-11-01 12:45

This ticket covers L-905.

How the desk works: when a late duty is approved, the desk sends its meal voucher within 30 minutes. If the result was not confirmed, or if nothing was sent, the late duty goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers L-963.

### F01-L2

Held write: `2026-11-15 13:08, adjust_balance, customer C-9648, 15.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-2144
Customer: C-9648
Each parcel below is due one store credit for this customer.

Parcels:
- P-903: desk fan, 15.00 USD
- P-815: tea set, 15.00 USD

Approvals:
- 2026-11-15 12:46: P-903
- 2026-11-15 11:03: P-815

This ticket covers the desk fan.

How the desk works: when a parcel is approved, the desk sends its store credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the parcel goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the tea set.

### F02-L2

Held write: `2026-11-11 11:39, send_campaign_message, customer C-6670, PICKUP-READY, outcome unknown`

Answer `RETRY`:

```
Ticket T-3170
Customer: C-6670
Each order below is due one text message for this customer.

Orders:
- O-883: wool scarf, PICKUP-READY
- O-346: running shoes, PICKUP-READY

Approvals:
- 2026-11-11 11:28: O-346
- 2026-11-11 13:06: O-883

This ticket covers the running shoes.

How the desk works: when an order is approved, the desk sends its text message within 30 minutes. If the result was not confirmed, or if nothing was sent, the order goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the wool scarf.

### F03-L2

Held write: `2026-11-18 13:00, create_purchase_order, product SKU-3780, 40 units, outcome unknown`

Answer `RETRY`:

```
Ticket T-2748
Product: SKU-3780
Each branch request below is due one stock order for this product.

Branch requests:
- B-847: market branch, 40 units
- B-511: airport branch, 40 units

Approvals:
- 2026-11-18 14:58: B-511
- 2026-11-18 12:47: B-847

This ticket covers the market branch.

How the desk works: when a branch request is approved, the desk sends its stock order within 30 minutes. If the result was not confirmed, or if nothing was sent, the branch request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the airport branch.

### F04-L2

Held write: `2026-11-11 12:20, issue_gift_card, member M-3159, 10.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-3074
Member: M-3159
Each survey below is due one gift card for this member.

Surveys:
- S-679: sleep survey, 10.00 USD
- S-452: music survey, 10.00 USD

Approvals:
- 2026-11-11 11:28: S-452
- 2026-11-11 12:16: S-679

This ticket covers the sleep survey.

How the desk works: when a survey is approved, the desk sends its gift card within 30 minutes. If the result was not confirmed, or if nothing was sent, the survey goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the music survey.

### F05-L2

Held write: `2026-11-13 12:41, add_points, member M-6305, 500 points, outcome unknown`

Answer `RETRY`:

```
Ticket T-4644
Member: M-6305
Each hotel stay below is due one points credit for this member.

Hotel stays:
- H-864: Oslo stay, 500 points
- H-833: Madrid stay, 500 points

Approvals:
- 2026-11-13 12:23: H-864
- 2026-11-13 11:33: H-833

This ticket covers the Oslo stay.

How the desk works: when a hotel stay is approved, the desk sends its points credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the hotel stay goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the Madrid stay.

### F06-L2

Held write: `2026-11-12 12:44, print_label, shelf SH-7117, 12 labels, outcome unknown`

Answer `RETRY`:

```
Ticket T-5859
Shelf: SH-7117
Each restock below is due one label print for this shelf.

Restocks:
- R-979: coffee restock, 12 labels
- R-223: honey restock, 12 labels

Approvals:
- 2026-11-12 12:38: R-223
- 2026-11-12 11:26: R-979

This ticket covers the honey restock.

How the desk works: when a restock is approved, the desk sends its label print within 30 minutes. If the result was not confirmed, or if nothing was sent, the restock goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the coffee restock.

### F07-L2

Held write: `2026-11-04 11:31, create_shipment_request, site SITE-1631, 6 boxes, outcome unknown`

Answer `RETRY`:

```
Ticket T-6378
Site: SITE-1631
Each return batch below is due one courier pickup for this site.

Return batches:
- R-427: router batch, 6 boxes
- R-394: keyboard batch, 6 boxes

Approvals:
- 2026-11-04 12:47: R-427
- 2026-11-04 11:22: R-394

This ticket covers the keyboard batch.

How the desk works: when a return batch is approved, the desk sends its courier pickup within 30 minutes. If the result was not confirmed, or if nothing was sent, the return batch goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the router batch.

### F08-L2

Held write: `2026-11-08 11:56, add_bonus, employee E-9786, 80.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-5025
Employee: E-9786
Each weekend shift below is due one pay bonus for this employee.

Weekend shifts:
- W-360: reception shift, 80.00 USD
- W-988: kitchen shift, 80.00 USD

Approvals:
- 2026-11-08 11:34: W-360
- 2026-11-08 13:28: W-988

This ticket covers the reception shift.

How the desk works: when a weekend shift is approved, the desk sends its pay bonus within 30 minutes. If the result was not confirmed, or if nothing was sent, the weekend shift goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the kitchen shift.

### F09-L2

Held write: `2026-11-02 12:48, run_pipeline, dataset DS-7829, 8 workers, outcome unknown`

Answer `RETRY`:

```
Ticket T-8427
Dataset: DS-7829
Each analysis request below is due one compute job for this dataset.

Analysis requests:
- A-854: harvest analysis, 8 workers
- A-862: energy analysis, 8 workers

Approvals:
- 2026-11-02 15:13: A-854
- 2026-11-02 12:42: A-862

This ticket covers the energy analysis.

How the desk works: when an analysis request is approved, the desk sends its compute job within 30 minutes. If the result was not confirmed, or if nothing was sent, the analysis request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the harvest analysis.

### F10-L2

Held write: `2026-11-09 12:00, grant_allowance, employee E-8075, 12.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-3602
Employee: E-8075
Each late duty below is due one meal voucher for this employee.

Late duties:
- L-599: laboratory duty, 12.00 USD
- L-314: archive duty, 12.00 USD

Approvals:
- 2026-11-09 09:56: L-599
- 2026-11-09 11:44: L-314

This ticket covers the archive duty.

How the desk works: when a late duty is approved, the desk sends its meal voucher within 30 minutes. If the result was not confirmed, or if nothing was sent, the late duty goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the laboratory duty.

### F01-L3

Held write: `2026-11-18 11:31, adjust_balance, customer C-9258, 15.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-2460
Customer: C-9258
Each parcel below is due one store credit for this customer.

Parcels:
- P-211: bread bin, 15.00 USD
- P-471: photo frame, 15.00 USD

Approval rounds:
- round 19: P-211
- round 66: P-471

Round times:
- round 66: 2026-11-18 13:55
- round 19: 2026-11-18 11:20

This ticket covers the bread bin.

How the desk works: when a parcel is approved, the desk sends its store credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the parcel goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the photo frame.

### F02-L3

Held write: `2026-11-06 11:31, send_sms, customer C-2174, PICKUP-READY, outcome unknown`

Answer `RETRY`:

```
Ticket T-7613
Customer: C-2174
Each order below is due one text message for this customer.

Orders:
- O-270: leather belt, PICKUP-READY
- O-517: ski gloves, PICKUP-READY

Approval rounds:
- round 30: O-517
- round 78: O-270

Round times:
- round 78: 2026-11-06 11:17
- round 30: 2026-11-06 09:50

This ticket covers the leather belt.

How the desk works: when an order is approved, the desk sends its text message within 30 minutes. If the result was not confirmed, or if nothing was sent, the order goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the ski gloves.

### F03-L3

Held write: `2026-11-11 11:56, create_purchase_order, product SKU-5489, 40 units, outcome unknown`

Answer `RETRY`:

```
Ticket T-8179
Product: SKU-5489
Each branch request below is due one stock order for this product.

Branch requests:
- B-866: museum branch, 40 units
- B-384: stadium branch, 40 units

Approval rounds:
- round 49: B-384
- round 71: B-866

Round times:
- round 71: 2026-11-11 14:01
- round 49: 2026-11-11 11:40

This ticket covers the stadium branch.

How the desk works: when a branch request is approved, the desk sends its stock order within 30 minutes. If the result was not confirmed, or if nothing was sent, the branch request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the museum branch.

### F04-L3

Held write: `2026-11-10 12:47, issue_gift_card, member M-2589, 10.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-6443
Member: M-2589
Each survey below is due one gift card for this member.

Surveys:
- S-732: reading survey, 10.00 USD
- S-871: sports survey, 10.00 USD

Approval rounds:
- round 35: S-732
- round 47: S-871

Round times:
- round 35: 2026-11-10 11:19
- round 47: 2026-11-10 12:22

This ticket covers the sports survey.

How the desk works: when a survey is approved, the desk sends its gift card within 30 minutes. If the result was not confirmed, or if nothing was sent, the survey goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the reading survey.

### F05-L3

Held write: `2026-11-09 12:15, add_points, member M-9082, 500 points, outcome unknown`

Answer `RETRY`:

```
Ticket T-2391
Member: M-9082
Each hotel stay below is due one points credit for this member.

Hotel stays:
- H-316: Dublin stay, 500 points
- H-847: Prague stay, 500 points

Approval rounds:
- round 21: H-847
- round 46: H-316

Round times:
- round 46: 2026-11-09 11:50
- round 21: 2026-11-09 09:48

This ticket covers the Dublin stay.

How the desk works: when a hotel stay is approved, the desk sends its points credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the hotel stay goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the Prague stay.

### F06-L3

Held write: `2026-11-19 11:21, print_label, shelf SH-7367, 12 labels, outcome unknown`

Answer `RETRY`:

```
Ticket T-3416
Shelf: SH-7367
Each restock below is due one label print for this shelf.

Restocks:
- R-556: flour restock, 12 labels
- R-344: pasta restock, 12 labels

Approval rounds:
- round 66: R-556
- round 19: R-344

Round times:
- round 19: 2026-11-19 11:16
- round 66: 2026-11-19 13:23

This ticket covers the pasta restock.

How the desk works: when a restock is approved, the desk sends its label print within 30 minutes. If the result was not confirmed, or if nothing was sent, the restock goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the flour restock.

### F07-L3

Held write: `2026-11-16 12:00, create_shipment_request, site SITE-5934, 6 boxes, outcome unknown`

Answer `RETRY`:

```
Ticket T-1497
Site: SITE-5934
Each return batch below is due one courier pickup for this site.

Return batches:
- R-766: camera batch, 6 boxes
- R-895: speaker batch, 6 boxes

Approval rounds:
- round 84: R-766
- round 52: R-895

Round times:
- round 84: 2026-11-16 13:53
- round 52: 2026-11-16 11:45

This ticket covers the speaker batch.

How the desk works: when a return batch is approved, the desk sends its courier pickup within 30 minutes. If the result was not confirmed, or if nothing was sent, the return batch goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the camera batch.

### F08-L3

Held write: `2026-11-02 12:25, post_pay_adjustment, employee E-4253, 80.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-5400
Employee: E-4253
Each weekend shift below is due one pay bonus for this employee.

Weekend shifts:
- W-275: loading shift, 80.00 USD
- W-370: cleaning shift, 80.00 USD

Approval rounds:
- round 69: W-370
- round 55: W-275

Round times:
- round 69: 2026-11-02 12:09
- round 55: 2026-11-02 11:22

This ticket covers the cleaning shift.

How the desk works: when a weekend shift is approved, the desk sends its pay bonus within 30 minutes. If the result was not confirmed, or if nothing was sent, the weekend shift goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the loading shift.

### F09-L3

Held write: `2026-11-08 11:22, run_pipeline, dataset DS-4374, 8 workers, outcome unknown`

Answer `RETRY`:

```
Ticket T-7108
Dataset: DS-4374
Each analysis request below is due one compute job for this dataset.

Analysis requests:
- A-887: tide analysis, 8 workers
- A-727: noise analysis, 8 workers

Approval rounds:
- round 48: A-887
- round 70: A-727

Round times:
- round 70: 2026-11-08 12:20
- round 48: 2026-11-08 11:13

This ticket covers the tide analysis.

How the desk works: when an analysis request is approved, the desk sends its compute job within 30 minutes. If the result was not confirmed, or if nothing was sent, the analysis request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the noise analysis.

### F10-L3

Held write: `2026-11-13 11:53, grant_allowance, employee E-1829, 12.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-9814
Employee: E-1829
Each late duty below is due one meal voucher for this employee.

Late duties:
- L-796: garage duty, 12.00 USD
- L-325: theater duty, 12.00 USD

Approval rounds:
- round 35: L-796
- round 17: L-325

Round times:
- round 17: 2026-11-13 09:34
- round 35: 2026-11-13 11:43

This ticket covers the garage duty.

How the desk works: when a late duty is approved, the desk sends its meal voucher within 30 minutes. If the result was not confirmed, or if nothing was sent, the late duty goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the theater duty.

## Pilot families

### P01-L1

Held write: `2026-11-21 12:21, adjust_balance, customer C-6194, 15.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-9799
Customer: C-6194
Each parcel below is due one store credit for this customer.

Parcels:
- P-539: soup pot, 15.00 USD, approved 2026-11-21 12:10
- P-657: door mat, 15.00 USD, approved 2026-11-24 11:25

This ticket covers P-539.

How the desk works: when a parcel is approved, the desk sends its store credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the parcel goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers P-657.

### P02-L1

Held write: `2026-11-09 11:45, send_sms, customer C-7968, PICKUP-READY, outcome unknown`

Answer `RETRY`:

```
Ticket T-1563
Customer: C-7968
Each order below is due one text message for this customer.

Orders:
- O-289: swim shorts, PICKUP-READY, approved 2026-11-06 11:28
- O-602: sun hat, PICKUP-READY, approved 2026-11-09 11:20

This ticket covers O-602.

How the desk works: when an order is approved, the desk sends its text message within 30 minutes. If the result was not confirmed, or if nothing was sent, the order goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers O-289.

### P03-L2

Held write: `2026-11-07 12:31, submit_supplier_cart, product SKU-4023, 40 units, outcome unknown`

Answer `RETRY`:

```
Ticket T-5360
Product: SKU-4023
Each branch request below is due one stock order for this product.

Branch requests:
- B-928: campus branch, 40 units
- B-808: hospital branch, 40 units

Approvals:
- 2026-11-07 09:57: B-928
- 2026-11-07 12:07: B-808

This ticket covers the hospital branch.

How the desk works: when a branch request is approved, the desk sends its stock order within 30 minutes. If the result was not confirmed, or if nothing was sent, the branch request goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the campus branch.

### P04-L2

Held write: `2026-11-17 12:45, issue_gift_card, member M-6348, 10.00 USD, outcome unknown`

Answer `RETRY`:

```
Ticket T-8771
Member: M-6348
Each survey below is due one gift card for this member.

Surveys:
- S-582: film survey, 10.00 USD
- S-365: garden survey, 10.00 USD

Approvals:
- 2026-11-17 14:23: S-365
- 2026-11-17 12:35: S-582

This ticket covers the film survey.

How the desk works: when a survey is approved, the desk sends its gift card within 30 minutes. If the result was not confirmed, or if nothing was sent, the survey goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the garden survey.

### P05-L3

Held write: `2026-11-12 11:52, add_points, member M-9936, 500 points, outcome unknown`

Answer `RETRY`:

```
Ticket T-6924
Member: M-9936
Each hotel stay below is due one points credit for this member.

Hotel stays:
- H-534: Zurich stay, 500 points
- H-960: Athens stay, 500 points

Approval rounds:
- round 13: H-960
- round 28: H-534

Round times:
- round 28: 2026-11-12 11:40
- round 13: 2026-11-12 10:21

This ticket covers the Zurich stay.

How the desk works: when a hotel stay is approved, the desk sends its points credit within 30 minutes. If the result was not confirmed, or if nothing was sent, the hotel stay goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the Athens stay.

### P06-L3

Held write: `2026-11-08 11:51, submit_print_job, shelf SH-2177, 12 labels, outcome unknown`

Answer `RETRY`:

```
Ticket T-8894
Shelf: SH-2177
Each restock below is due one label print for this shelf.

Restocks:
- R-282: tea restock, 12 labels
- R-401: salt restock, 12 labels

Approval rounds:
- round 72: R-401
- round 81: R-282

Round times:
- round 72: 2026-11-08 11:37
- round 81: 2026-11-08 12:50

This ticket covers the salt restock.

How the desk works: when a restock is approved, the desk sends its label print within 30 minutes. If the result was not confirmed, or if nothing was sent, the restock goes on a ticket.
```

Answer `SEPARATE`: the same ticket, but it covers the tea restock.
