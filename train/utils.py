import kss

def split_sentences_korean(text):
    return kss.split_sentences(text)

def make_chunks_sliding(sentences, n=5, stride=2):
    return [' '.join(sentences[i:i+n]) for i in range(0, len(sentences) - n + 1, stride)]

def make_chunks(content_list, y_labels, n=5):
    chunked_texts = []
    chunked_labels = []

    for content, label in zip(content_list, y_labels):
        # 1. 한국어 문장 분리
        sentences = split_sentences_korean(content)
        
        # 2. 문장 수가 n보다 적으면 스킵
        if len(sentences) < n:
            continue

        # 3. 슬라이딩 chunk 생성
        chunks = make_chunks_sliding(sentences, n=n, stride=2)

        # 4. chunk와 해당 라벨 확장
        chunked_texts.extend(chunks)
        chunked_labels.extend([label] * len(chunks))
        
    return chunked_texts, chunked_labels