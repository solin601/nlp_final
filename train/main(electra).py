import pandas as pd 
from utils import make_chunks
from sklearn.model_selection import train_test_split 
from torch.utils.data import DataLoader   
from transformers import ElectraTokenizer, ElectraForSequenceClassification
from datasets import Dataset
import torch.nn as nn
import torch
from transformers import AdamW, get_linear_schedule_with_warmup
from sklearn.metrics import accuracy_score

df = pd.read_csv('./blog2.csv')

content_list = df['content'].tolist()
y_labels = df['label'].tolist() 

X, y = make_chunks(content_list, y_labels, n=5)

X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp)

print(f"Train size: {len(X_train)}")
print(f"Validation size: {len(X_val)}")
print(f"Test size: {len(X_test)}")

model = ElectraForSequenceClassification.from_pretrained(
    "monologg/koelectra-base-v3-discriminator", 
    num_labels=2  # 예: 이진 분류면 2
)
tokenizer = ElectraTokenizer.from_pretrained("monologg/koelectra-base-v3-discriminator")

def tokenize_function(examples):
    return tokenizer(
        examples['text'],
        truncation=True,
        padding='max_length',
        max_length=256,  # 5문장 chunk에 맞는 길이(필요에 따라 조정)
    )

BATCH_SIZE = 16
MAX_LEN = 256

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
model = model.to(device) 

train_data = Dataset.from_dict({"text": X_train, "labels": y_train})
val_data = Dataset.from_dict({"text": X_val, "labels": y_val})
test_data = Dataset.from_dict({"text": X_test, "labels": y_test})

# Tokenizer 적용
tokenized_train = train_data.map(tokenize_function, batched=True)
tokenized_val = val_data.map(tokenize_function, batched=True)
tokenized_test = test_data.map(tokenize_function, batched=True)

# 필요한 column만 선택하고 PyTorch tensor 형식으로 변환
tokenized_train.set_format("torch", columns=["input_ids", "attention_mask", "labels"])
tokenized_val.set_format("torch", columns=["input_ids", "attention_mask", "labels"])
tokenized_test.set_format("torch", columns=["input_ids", "attention_mask", "labels"])

# DataLoader에 넘길 dataset으로 정의
train_dataset = tokenized_train
val_dataset = tokenized_val
test_dataset = tokenized_test

train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE)
test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE)

optimizer = AdamW(model.parameters(), lr=2e-5)
total_steps = len(train_loader) * 3  # 예: 3 epochs
scheduler = get_linear_schedule_with_warmup(
    optimizer,
    num_warmup_steps=0,
    num_training_steps=total_steps
)
criterion = nn.CrossEntropyLoss()

def train_epoch(model, loader, optimizer, criterion, scheduler):
    model.train()
    total_loss = 0
    for batch in loader:
        optimizer.zero_grad()
        input_ids = batch['input_ids'].to(device)
        attention_mask = batch['attention_mask'].to(device)
        labels = batch['labels'].to(device)
        outputs = model(input_ids=input_ids, attention_mask=attention_mask)
        loss = criterion(outputs.logits, labels)
        loss.backward()
        optimizer.step()
        scheduler.step()
        total_loss += loss.item()
    return total_loss / len(loader)

def eval_epoch(model, loader, criterion):
    model.eval()
    total_loss = 0
    preds, trues = [], []
    with torch.no_grad():
        for batch in loader:
            input_ids = batch['input_ids'].to(device)
            attention_mask = batch['attention_mask'].to(device)
            labels = batch['labels'].to(device)
            outputs = model(input_ids=input_ids, attention_mask=attention_mask)
            loss = criterion(outputs.logits, labels)
            total_loss += loss.item()
            preds.extend(outputs.logits.argmax(dim=1).cpu().numpy())
            trues.extend(labels.cpu().numpy())
    acc = accuracy_score(trues, preds)
    return total_loss / len(loader), acc

EPOCHS = 10
for epoch in range(EPOCHS):
    train_loss = train_epoch(model, train_loader, optimizer, criterion, scheduler)
    val_loss, val_acc = eval_epoch(model, val_loader, criterion)
    print(f"Epoch {epoch+1}/{EPOCHS} | Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.4f}") 
    
test_loss, test_acc = eval_epoch(model, test_loader, criterion)
print(f"Test Loss: {test_loss:.4f} | Test Acc: {test_acc:.4f}") 