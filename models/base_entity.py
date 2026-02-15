class baseModel: 
    def __init__(self, id ):
        self.id = id 

    def to_dict(self):
        'converte em dicionario para ser salvo em json para podemos usa como banco de dados'
        return {"id": self.id}
    
    
    "essa classe serve para ser herdada por outras classes"

    @classmethod
    def from_dict(cls,data):
        "cria uma instancia a partir de um dicionario "
        "para que possamos usar o metodo to_dict"
        "isso permite que possamos usar o metodo to_dict"
        "para que possamos usa o metodo to dict que serve para salvar em json"
        return cls(data['id']) 

    def __repr__(self):
        "retorna uma string que representa a instancia exemplo <id>"
        return f"<ID: {self.id}>"
    

