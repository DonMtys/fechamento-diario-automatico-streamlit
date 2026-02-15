from .Basemodel import BaseModel

class tarefa(BaseModel):
    def __init__(self, id, nome, descricao, id_lista):
        super().__init__(id)
        self.nome = nome
        self.descricao = descricao
        self.id_lista = id_lista
    def to_dict(self):
        return {
            'id': self.id,
            'nome': self.nome,
            'descricao': self.descricao,
            'id_lista': self.id_lista
        }
    @classmethod
    def from_dict(cls, data):
        return cls(
            id=data['id'],
            nome=data['nome'],
            descricao=data['descricao'],
            id_lista=data['id_lista']
        )
    def exibir(self):
        status = "Concluída" if self.concluida else "Pendente"
        return f"tarefas {self.descricao} | status {status} | id_lista {self.id_lista}"
