from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import os
from google import genai
from google.genai import types

app = FastAPI(title="Inventory Demand & Stock Analysis API", version="2.4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_FILE = "sales_demand_data.csv"

# Initialize Gemini Client securely using an environment variable
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

def init_rich_dataset():
    if not os.path.exists(DATA_FILE):
        data = {
            "ProductID": [201, 202, 203, 204, 205, 206, 207, 208, 209, 210],
            "ProductName": [
                "UltraWide Curved Monitor", "Ergonomic Mesh Chair", "Wireless Mechanical Keyboard",
                "USB-C Multiport Hub", "4K Ultra HD Webcam", "Smart LED Desk Lamp",
                "Noise-Canceling Headset", "External SSD 1TB", "Laptop Cooling Pad", "Precision Gaming Mouse"
            ],
            "Category": [
                "Hardware", "Furniture", "Peripherals", 
                "Accessories", "Hardware", "Smart Home", 
                "Peripherals", "Storage", "Accessories", "Peripherals"
            ],
            "CurrentStock": [4, 2, 8, 30, 6, 14, 5, 12, 18, 3],
            "AvgDailySales": [1.2, 0.4, 2.5, 4.0, 1.0, 1.5, 2.0, 2.2, 1.8, 3.1],
            "LeadTimeDays": [7, 14, 5, 3, 6, 8, 5, 4, 3, 6],
            "SafetyStock": [6, 3, 10, 12, 4, 5, 8, 7, 6, 9]
        }
        df = pd.DataFrame(data)
        df.to_csv(DATA_FILE, index=False)

init_rich_dataset()

class LoginRequest(BaseModel):
    username: str
    password: str

class ProductCreate(BaseModel):
    ProductID: int
    ProductName: str
    Category: str
    CurrentStock: int
    AvgDailySales: float
    LeadTimeDays: int
    SafetyStock: int

class ChatRequest(BaseModel):
    message: str

@app.post("/api/auth/login")
def login(creds: LoginRequest):
    if creds.username == "admin" and creds.password == "securepass2026":
        return {"status": "success", "token": "jwt_auth_token_inventory_991", "role": "Inventory Director"}
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials provided")

@app.get("/api/inventory")
def get_inventory_analysis():
    if not os.path.exists(DATA_FILE):
        init_rich_dataset()
    
    df = pd.read_csv(DATA_FILE)
    df['ReorderPoint'] = (df['AvgDailySales'] * df['LeadTimeDays']) + df['SafetyStock']
    df['NeedsRestock'] = df['CurrentStock'] <= df['ReorderPoint']
    df['SuggestedOrderQty'] = df.apply(
        lambda row: int((row['ReorderPoint'] * 2) - row['CurrentStock']) if row['NeedsRestock'] else 0, 
        axis=1
    )
    return df.to_dict(orient="records")

@app.post("/api/inventory/add")
def add_product(product: ProductCreate):
    df = pd.read_csv(DATA_FILE)
    if product.ProductID in df['ProductID'].values:
        raise HTTPException(status_code=400, detail="Product SKU already exists.")
    
    new_row = pd.DataFrame([product.dict()])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(DATA_FILE, index=False)
    return {"status": "success", "message": "Product successfully added to inventory catalog."}

@app.post("/api/ai/chat")
def ai_chat(req: ChatRequest):
    try:
        df = pd.read_csv(DATA_FILE)
        df['ReorderPoint'] = (df['AvgDailySales'] * df['LeadTimeDays']) + df['SafetyStock']
        df['NeedsRestock'] = df['CurrentStock'] <= df['ReorderPoint']
        inventory_context = df.to_string(index=False)

        response = client.models.generate_content(
            model='gemini-3.6-flash',
            contents=req.message,
            config=types.GenerateContentConfig(
                system_instruction=f"You are an expert AI Supply Chain Director and Assistant inside Boss Prince Patel's enterprise inventory dashboard. You have direct access to the live inventory database below. Answer questions, solve real operational problems, suggest ideas, and behave with advanced intelligence.\n\nLive Inventory Data:\n{inventory_context}",
                temperature=0.7,
            ),
        )
        return {"response": response.text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Engine Error: {str(e)}")