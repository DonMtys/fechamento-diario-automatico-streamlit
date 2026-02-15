from .base_entity import baseModel

class Lista(BaseModel):
    
    def __init__(self, id , nome , id_usuario):
        super().__init__(id)
#super () é usado para chamar métodos da classe pai
        self.nome = nome
        self.id_usuario = id_usuario 

    def to_dict(self):
            #converte em um dicionario para ser salvo em json para podemos usa como banco de dados
            # foi herada da classe pai
        return {
            'id': self.id, 
            'nome': self.nome,
            'id_usuario': self.id_usuario
        }
        
    @classmethod 
    #por que criamos uma classmethod aqui ? 
    def from_dict(cls, data):
        return cls(
            data['id'],
            data['nome'],
            data['id_usuario']

        )
    
    def exibir(self):
        return f"Lista(id={self.id}, nome='{self.nome}', id_usuario={self.id_usuario})"


        