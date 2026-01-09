import pandas as pd 
from utils import make_chunks
from sklearn.model_selection import train_test_split
from models.KoBERT import KoBertClassifier, KoBertDataset 
from torch.utils.data import DataLoader 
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
  
from transformers import AutoModel, AutoTokenizer

model = AutoModel.from_pretrained("monologg/kobert")
tokenizer = AutoTokenizer.from_pretrained("monologg/kobert", trust_remote_code=True)

BATCH_SIZE = 16
MAX_LEN = 256

train_dataset = KoBertDataset(X_train, y_train, tokenizer, max_len=MAX_LEN)
val_dataset = KoBertDataset(X_val, y_val, tokenizer, max_len=MAX_LEN)
test_dataset = KoBertDataset(X_test, y_test, tokenizer, max_len=MAX_LEN)

train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE)
test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE) 

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

NUM_CLASSES = len(set(y_train))
kobert = AutoModel.from_pretrained("monologg/kobert")
model = KoBertClassifier(kobert, NUM_CLASSES)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)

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
        outputs = model(input_ids, attention_mask)
        loss = criterion(outputs, labels)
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
            outputs = model(input_ids, attention_mask)
            loss = criterion(outputs, labels)
            total_loss += loss.item()
            preds.extend(outputs.argmax(dim=1).cpu().numpy())
            trues.extend(labels.cpu().numpy())
    acc = accuracy_score(trues, preds)
    return total_loss / len(loader), acc

EPOCHS = 10
for epoch in range(EPOCHS):
    train_loss = train_epoch(model, train_loader, optimizer, criterion, scheduler)
    val_loss, val_acc = eval_epoch(model, val_loader, criterion)
    print(f"Epoch {epoch+1}/{EPOCHS} | Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.4f}")

save_dir = "./kobert_classifier"
torch.save(model.state_dict(), f"{save_dir}/model.pth") 
tokenizer.save_pretrained(save_dir)

test_loss, test_acc = eval_epoch(model, test_loader, criterion)
print(f"Test Loss: {test_loss:.4f} | Test Acc: {test_acc:.4f}") 