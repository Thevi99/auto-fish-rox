# Auto-Click (Template Matching)

ระบบ auto click ใช้ OpenCV หา "ปุ่ม" บนหน้าจอแล้วคลิก ไม่ต้อง train AI

## ติดตั้ง (ครั้งแรก)

```powershell
cd C:\Users\raysh\Desktop\AutoClick
pip install -r requirements.txt
```

## 1. แคปภาพปุ่ม

เปิดเกม/โปรแกรมที่อยากใช้ แล้วรัน:

```powershell
python capture.py start_button
```

จอจะมืดลง ลากเมาส์เลือกพื้นที่ปุ่ม → ปล่อยเมาส์ → ได้ไฟล์ `templates/start_button.png`

ทำซ้ำกับปุ่มอื่นๆ:
```powershell
python capture.py confirm
python capture.py claim_reward
```

## 2. แก้ config.json

เปิด `config.json` แล้วเพิ่ม/แก้ entry ตามปุ่มที่แคปมา:

```json
{
  "name": "claim_reward",
  "template": "claim_reward.png",
  "threshold": 0.85,        // ความใกล้เคียง 0.0-1.0 (สูง=แม่นกว่า แต่อาจไม่เจอ)
  "cooldown_ms": 2000,      // กันคลิกซ้ำ
  "click_offset": [0, 0],   // ออฟเซ็ตจากกลางปุ่ม (px)
  "click_type": "left",     // left | right | double
  "enabled": true
}
```

## 3. รัน

```powershell
python autoclick.py
```

- **F8** = เริ่ม / หยุด สแกน
- **F9** = ออก
- **เลื่อนเมาส์ไปมุมบนซ้ายของจอ** = failsafe หยุดทันที

## Tips

- ถ้าหาปุ่มไม่เจอ → ลดค่า `threshold` (เช่น 0.75)
- ถ้าคลิกผิดปุ่ม → เพิ่ม `threshold` (เช่น 0.92) หรือแคปภาพให้เจาะจงขึ้น
- ลำดับใน `buttons` คือลำดับความสำคัญ — ปุ่มบนสุดเจอก่อนได้คลิกก่อน
- ถ้าเกมขยับ resolution → ต้องแคปใหม่ (template matching ไวต่อขนาด)
