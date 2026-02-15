from .base_entity import BaseModel

class Usuario(BaseModel):
    def __init__(self, id, nome, email, nascimento):
        super().__init__(id)  # Chama o construtor da classe pai
        self.nome = nome
        self.email = email
        self.nascimento = nascimento

    def to_dict(self): # Converte o usuário em um dicionário
        return {
            'id': self.id,
            'nome': self.nome,
            'email': self.email,
            'nascimento': self.nascimento
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            id=data['id'],
            nome=data['nome'],
            email=data['email'],
            nascimento=data['nascimento']
        )
    def exibir(self):
        return f"Usuario(id={self.id}, nome='{self.nome}', email='{self.email}', nascimento='{self.nascimento}')"
