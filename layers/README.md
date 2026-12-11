# Lambda layers

## pg-pyjwt

Thư viện PyJWT cho Lambda Authorizer và script kiểm thử. Runtime Lambda Python không có sẵn PyJWT nên phải đóng gói thành layer.

Build trên Windows PowerShell (từ thư mục gốc repo):

```powershell
powershell -ExecutionPolicy Bypass -File layers\pyjwt\build_layer.ps1
```

Kết quả: `layers/pyjwt/pg-pyjwt.zip`, bên trong có thư mục `python/`. File zip và thư mục `python/` không commit (đã có trong `.gitignore`).

Tạo layer trên Console: Lambda → Layers → Create layer, tên `pg-pyjwt`, upload zip, Compatible runtimes `Python 3.12`, Architecture `x86_64`.

Phiên bản PyJWT cố định trong `requirements.txt`.
