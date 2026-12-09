# เชื่อม Leaderboard กับ Firebase (ฟรี · ทำครั้งเดียว ประมาณ 10 นาที)

ทำบนคอมพิวเตอร์ด้วยบัญชี Google ของคุณ

## 1. สร้างโปรเจกต์
1. เปิด https://console.firebase.google.com แล้วกด **Create a project / เพิ่มโปรเจกต์**
2. ตั้งชื่อ เช่น `tajweed-rank` (ปิด Google Analytics ได้ ไม่จำเป็น) แล้วกด Create

## 2. เปิดการเข้าระบบแบบไม่ระบุตัวตน (Anonymous)
1. เมนูซ้าย **Build → Authentication** แล้วกด **Get started**
2. แท็บ **Sign-in method** เลือก **Anonymous** แล้วกด **Enable** และ **Save**
   (แต่ละเครื่องจะได้รหัสลับของตัวเอง แก้ได้เฉพาะคะแนนของตัวเอง ไม่ต้องสมัครสมาชิก)

## 3. สร้างฐานข้อมูล Firestore
1. เมนูซ้าย **Build → Firestore Database** แล้วกด **Create database**
2. Location: เลือก `asia-southeast1 (Singapore)` (ใกล้ไทยที่สุด)
3. เลือก **Start in production mode** แล้วกด Create
4. ไปที่แท็บ **Rules** ลบของเดิมทิ้ง แล้ววางกฎนี้ จากนั้นกด **Publish**

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /lb/{uid} {
      allow read: if true;
      allow write: if request.auth != null && request.auth.uid == uid
        && request.resource.data.keys().hasOnly(['name','ok','items','upd'])
        && request.resource.data.name is string && request.resource.data.name.size() <= 30
        && request.resource.data.ok is bool
        && request.resource.data.items is string && request.resource.data.items.size() < 20000
        && request.resource.data.upd is int;
    }
  }
}
```

## 4. เอากุญแจ 2 ตัวมาใส่ในเว็บ
1. กดรูปฟันเฟือง ⚙ (ข้างคำว่า Project Overview) แล้วเลือก **Project settings**
2. แท็บ General เลื่อนลงไปที่ **Your apps** กดไอคอน **`</>`** (Web) ตั้งชื่อแอปอะไรก็ได้ แล้วกด Register (ไม่ต้องติ๊ก Hosting)
3. จะเห็นโค้ดที่มี `apiKey: "AIza..."` และ `projectId: "tajweed-rank"` ให้คัดลอกสองค่านี้ไว้
4. เปิด `index.html` ค้นหาบรรทัดนี้

   ```js
   const FB={apiKey:"",projectId:""};
   ```

   แล้วใส่ค่าที่คัดลอกมา เช่น

   ```js
   const FB={apiKey:"AIzaSyXXXXXXXXXXXXXXXX",projectId:"tajweed-rank"};
   ```

5. อัปโหลด `index.html` ขึ้น GitHub แล้วเปิดแอปและกด ⟳

> apiKey ของ Firebase เปิดเผยได้ ไม่ใช่รหัสลับ ความปลอดภัยมาจากกฎในขั้นที่ 3
> ถ้าอยากล็อกเพิ่ม: ไปที่ Google Cloud Console → APIs & Services → Credentials → เลือกคีย์นั้น → Website restrictions → ใส่ `taratornraks-lab.github.io/*`

## ข้อจำกัดของแผนฟรี (Spark)
- อ่านข้อมูลได้วันละ 50,000 ครั้ง การเปิดหน้าอันดับหนึ่งครั้งจะอ่าน 1 ครั้งต่อผู้เล่น 1 คน
  เช่น ถ้ามีผู้เล่น 100 คน เปิดหน้าอันดับได้ประมาณ 500 ครั้งต่อวัน ซึ่งเกินพอสำหรับมัดรอซะฮ์
- ถ้าเกินโควตา หน้าอันดับจะขึ้นว่าโหลดไม่สำเร็จจนถึงวันถัดไป ตัวแอปส่วนอื่นยังใช้ได้ปกติ

## ลบชื่อที่ไม่เหมาะสม
Firestore Database → Data → คอลเลกชัน `lb` → เลือกเอกสาร → ลบ (⋮ → Delete document)

## หมายเหตุ
คะแนนคำนวณจากประวัติแบบทดสอบในเครื่องของแต่ละคน คนที่ตั้งใจโกงด้วยการแก้โค้ดยังทำได้
ระบบนี้จึงเหมาะกับการให้กำลังใจกันในกลุ่ม ไม่เหมาะกับการแข่งชิงรางวัล
