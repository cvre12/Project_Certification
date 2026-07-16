import random

def main(args: dict = None):
    # 防止 None 报错
    if args is None:
        args = {}
    
    random_number = random.randint(5,9)
    # 创建数字到文档类型的映射字典
    doc_type_mapping = {
        3: "3",
        4: "4",
        5: "5",
        6: "6",
        7: "7",
        8: "8",
        9: "9",



        
    }
    
    # 获取对应的文档类型
    document_type = doc_type_mapping.get(random_number, "Unknown Type")
    
    return {
        "random_number": random_number,
        "document_type": document_type
    }
