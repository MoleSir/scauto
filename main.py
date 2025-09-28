from app.rag.database import KnowledgeBase

db = KnowledgeBase()

print('---------------------------------')
for res in db.search('Recommend the most appropriate normalization method for this dataset from the following options available in Seurat'):
    print(res.text)