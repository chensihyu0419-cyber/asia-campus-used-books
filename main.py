import os, uuid, shutil
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from pwdlib import PasswordHash
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, String, Integer, Float, Text, DateTime, ForeignKey, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session

DATA_DIR = Path(os.getenv("DATA_DIR", ".data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'books.db').as_posix()}")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-this-secret-before-deploying")
ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
class Book(Base):
    __tablename__ = "books"
    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(180), index=True)
    author: Mapped[str] = mapped_column(String(120), default="")
    publisher: Mapped[str] = mapped_column(String(120), default="")
    price: Mapped[float] = mapped_column(Float)
    condition: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(20), default="available", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    seller = relationship("User")
class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    sender = relationship("User")

Base.metadata.create_all(engine)
app = FastAPI(title="亞大校園二手書平台")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

def db():
    session = SessionLocal()
    try: yield session
    finally: session.close()

def token_for(user: User):
    exp = datetime.now(timezone.utc) + timedelta(days=7)
    return jwt.encode({"sub": str(user.id), "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)

def current_user(authorization: Optional[str] = Header(default=None), session: Session = Depends(db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "請先登入")
    try:
        payload = jwt.decode(authorization[7:], SECRET_KEY, algorithms=[ALGORITHM])
        user = session.get(User, int(payload["sub"]))
    except Exception:
        raise HTTPException(401, "登入已過期，請重新登入")
    if not user: raise HTTPException(401, "找不到會員")
    return user

def book_dict(b: Book):
    return {"id":b.id,"title":b.title,"author":b.author,"publisher":b.publisher,
            "price":b.price,"condition":b.condition,"description":b.description,
            "image_url":b.image_url,"status":b.status,"seller_name":b.seller.username,
            "seller_id":b.seller_id,"created_at":b.created_at.isoformat()}

@app.get("/")
def home(): return FileResponse("static/index.html")

@app.post("/api/register")
def register(username: str=Form(...), email: str=Form(...), password: str=Form(...), session: Session=Depends(db)):
    username, email = username.strip(), email.strip().lower()
    if len(username)<2 or len(password)<8: raise HTTPException(400,"暱稱至少 2 字，密碼至少 8 碼")
    if session.scalar(select(User).where((User.username==username)|(User.email==email))):
        raise HTTPException(409,"暱稱或 Email 已被使用")
    user=User(username=username,email=email,password_hash=password_hash.hash(password))
    session.add(user); session.commit(); session.refresh(user)
    return {"token":token_for(user),"user":{"id":user.id,"username":user.username}}

@app.post("/api/login")
def login(email: str=Form(...), password: str=Form(...), session: Session=Depends(db)):
    user=session.scalar(select(User).where(User.email==email.strip().lower()))
    if not user or not password_hash.verify(password,user.password_hash):
        raise HTTPException(401,"Email 或密碼錯誤")
    return {"token":token_for(user),"user":{"id":user.id,"username":user.username}}

@app.get("/api/me")
def me(user: User=Depends(current_user)):
    return {"id":user.id,"username":user.username,"email":user.email}

@app.get("/api/books")
def books(q: str="", status: str="available", session: Session=Depends(db)):
    stmt=select(Book).order_by(Book.created_at.desc())
    if status in ("available","sold"): stmt=stmt.where(Book.status==status)
    if q.strip(): stmt=stmt.where(Book.title.contains(q.strip()) | Book.author.contains(q.strip()))
    return [book_dict(b) for b in session.scalars(stmt).all()]

@app.get("/api/books/{book_id}")
def book_detail(book_id: int, session: Session=Depends(db)):
    b=session.get(Book,book_id)
    if not b: raise HTTPException(404,"找不到這本書")
    return book_dict(b)

@app.post("/api/books")
def create_book(title: str=Form(...), author: str=Form(""), publisher: str=Form(""),
                price: float=Form(...), condition: str=Form(...), description: str=Form(""),
                image: Optional[UploadFile]=File(None), user: User=Depends(current_user),
                session: Session=Depends(db)):
    if not title.strip() or price<0: raise HTTPException(400,"請填寫書名及正確價格")
    image_url=""
    if image and image.filename:
        ext=Path(image.filename).suffix.lower()
        if ext not in {".jpg",".jpeg",".png",".webp"}: raise HTTPException(400,"圖片僅支援 JPG、PNG、WEBP")
        content=image.file.read(5*1024*1024+1)
        if len(content)>5*1024*1024: raise HTTPException(400,"圖片不可超過 5MB")
        name=f"{uuid.uuid4().hex}{ext}"
        (UPLOAD_DIR/name).write_bytes(content); image_url=f"/uploads/{name}"
    b=Book(seller_id=user.id,title=title.strip(),author=author.strip(),publisher=publisher.strip(),
           price=price,condition=condition,description=description.strip(),image_url=image_url)
    session.add(b); session.commit(); session.refresh(b)
    return book_dict(b)

@app.get("/api/my/books")
def my_books(user: User=Depends(current_user), session: Session=Depends(db)):
    return [book_dict(b) for b in session.scalars(select(Book).where(Book.seller_id==user.id).order_by(Book.created_at.desc())).all()]

@app.patch("/api/books/{book_id}/status")
def update_status(book_id: int, status: str=Form(...), user: User=Depends(current_user), session: Session=Depends(db)):
    b=session.get(Book,book_id)
    if not b: raise HTTPException(404,"找不到這本書")
    if b.seller_id != user.id: raise HTTPException(403,"只有刊登這本書的賣家可以修改售出狀態")
    if status not in ("available","sold"): raise HTTPException(400,"狀態不正確")
    b.status=status; session.commit(); return {"ok":True,"status":b.status}

@app.delete("/api/books/{book_id}")
def delete_book(book_id: int, user: User=Depends(current_user), session: Session=Depends(db)):
    b=session.get(Book,book_id)
    if not b: raise HTTPException(404,"找不到這本書")
    if b.seller_id != user.id: raise HTTPException(403,"只能刪除自己刊登的書籍")
    session.delete(b); session.commit(); return {"ok":True}

@app.get("/api/books/{book_id}/messages")
def get_messages(book_id: int, session: Session=Depends(db)):
    if not session.get(Book,book_id): raise HTTPException(404,"找不到這本書")
    rows=session.scalars(select(Message).where(Message.book_id==book_id).order_by(Message.created_at.asc())).all()
    return [{"id":m.id,"sender_name":m.sender.username,"sender_id":m.sender_id,
             "content":m.content,"created_at":m.created_at.isoformat()} for m in rows]

@app.post("/api/books/{book_id}/messages")
def add_message(book_id: int, content: str=Form(...), user: User=Depends(current_user), session: Session=Depends(db)):
    if not session.get(Book,book_id): raise HTTPException(404,"找不到這本書")
    content=content.strip()
    if not content or len(content)>1000: raise HTTPException(400,"留言需為 1–1000 字")
    m=Message(book_id=book_id,sender_id=user.id,content=content)
    session.add(m); session.commit(); session.refresh(m)
    return {"id":m.id,"sender_name":user.username,"content":m.content,"created_at":m.created_at.isoformat()}
