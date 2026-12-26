# Prepared hint authoring

February regular practice has three prepared hints per lab. Write one Thai text per level that applies to both C and C++. Each level appears only on request and in order. The study sessions do not use prepared hints.

Use the following examples for a fictitious inventory problem where a student must accumulate accepted deliveries. They illustrate the amount of guidance appropriate at each level.

| Level | What it can reveal | Good example | Gives away too much |
| --- | --- | --- | --- |
| 1 | Restate the goal or suggest a mental check. | “Manually trace the public example. Which deliveries should affect the result?” | “The final total is computed by this update on each accepted row: …” |
| 2 | Identify the part of the reasoning to inspect and ask a focused question. | “Compare the running total just before and just after a delivery is rejected. What should stay the same?” | “Change the condition to its opposite.” |
| 3 | Suggest a concrete experiment or a checkable intermediate property using public material. | “Trace one accepted delivery followed by a rejected one. Record the running total after each and compare where your trace first differs.” | “Replace the update with this corrected statement: …” |

Do not provide a corrected line or fragment, the correct operator or value, or a direct verbal repair. Keep private tests, marked patterns, expected outputs and answer keys out of hints. Review all three levels together to make sure the combined guidance still leaves the student to work out the fix.

## Thai examples for the same exercise

Read the middle column in order as one student would see it. The last column is for authors only.

| ระดับ | คำใบ้ที่ใช้ได้ | ตัวอย่างที่เฉลยมากเกินไปและเหตุผล |
| --- | --- | --- |
| 1 | ลองอ่านตัวอย่างในโจทย์อีกครั้ง ยอดรวมที่โจทย์ถามถึงหมายถึงอะไร | “ตั้งยอดรวมไว้ที่ศูนย์ก่อนเริ่มอ่านรายการ” บอกค่าเริ่มต้นและตำแหน่งที่ต้องกำหนดค่า |
| 2 | ลองดูรายการที่ไม่ผ่านการตรวจรับ ยอดรวมก่อนและหลังอ่านรายการนี้ควรสัมพันธ์กันอย่างไร | “ถ้าไม่ผ่านการตรวจรับ ให้ข้ามรายการนี้ไปเลย” บอกวิธีจัดการกับรายการนั้นโดยตรง |
| 3 | ลองเขียนตารางสองแถว แถวแรกเป็นรายการที่ผ่านการตรวจรับ แถวถัดมาเป็นรายการที่ไม่ผ่าน จดยอดรวมที่คิดไว้หลังจบแต่ละแถว แล้วเทียบกับค่าที่โปรแกรมคำนวณได้ เริ่มต่างกันที่แถวไหน | “ย้ายคำสั่งบวกจำนวนสินค้าเข้าไปในเงื่อนไขที่ตรวจว่าผ่านการตรวจรับ” บอกตำแหน่งและวิธีแก้โค้ด |

After level 3 the student should have a way to locate a discrepancy. They still have to decide why it occurs and how to change their program.
