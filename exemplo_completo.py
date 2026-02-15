import json
import os

# Simulando suas classes (copiando a estrutura)
class BaseModel:
    def __init__(self, id):
        self.id = id
    
    def to_dict(self):
        return {"id": self.id}
    
    @classmethod
    def from_dict(cls, data):
        return cls(data['id'])
    
    def __repr__(self):
        return f"<ID: {self.id}>"

class Usuario(BaseModel):
    def __init__(self, id, nome, email, nascimento):
        super().__init__(id)
        self.nome = nome
        self.email = email
        self.nascimento = nascimento

    def to_dict(self):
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

# PROGRAMA COMPLETO DEMONSTRANDO O FUNCIONAMENTO
def main():
    print("=== PROGRAMA COMPLETO: to_dict() e from_dict() ===\n")
    
    # 1. CRIANDO USUÁRIOS
    print("1. CRIANDO USUÁRIOS:")
    usuario1 = Usuario(1, "João Silva", "joao@email.com", "1990-05-15")
    usuario2 = Usuario(2, "Maria Santos", "maria@email.com", "1985-12-03")
    
    print(f"   {usuario1.exibir()}")
    print(f"   {usuario2.exibir()}")
    print()
    
    # 2. CONVERTENDO PARA DICIONÁRIO (to_dict)
    print("2. CONVERTENDO PARA DICIONÁRIO (to_dict):")
    dict1 = usuario1.to_dict()
    dict2 = usuario2.to_dict()
    
    print(f"   Dict João: {dict1}")
    print(f"   Dict Maria: {dict2}")
    print()
    
    # 3. SALVANDO NO JSON (simulando banco de dados)
    print("3. SALVANDO NO ARQUIVO JSON:")
    usuarios_lista = [dict1, dict2]
    
    # Salvar no arquivo
    with open('usuarios.json', 'w', encoding='utf-8') as arquivo:
        json.dump(usuarios_lista, arquivo, indent=4, ensure_ascii=False)
    
    print("   ✅ Usuários salvos em 'usuarios.json'")
    print(f"   📄 Arquivo criado com {len(usuarios_lista)} usuários")
    print()
    
    # 4. CARREGANDO DO JSON
    print("4. CARREGANDO DO ARQUIVO JSON:")
    with open('usuarios.json', 'r', encoding='utf-8') as arquivo:
        dados_carregados = json.load(arquivo)
    
    print(f"   📥 Carregados {len(dados_carregados)} registros do JSON")
    print(f"   Dados: {dados_carregados}")
    print()
    
    # 5. RECRIANDO OBJETOS (from_dict)
    print("5. RECRIANDO OBJETOS (from_dict):")
    usuarios_recriados = []
    
    for dados in dados_carregados:
        usuario_recriado = Usuario.from_dict(dados)
        usuarios_recriados.append(usuario_recriado)
        print(f"   ✅ {usuario_recriado.exibir()}")
    
    print()
    
    # 6. VERIFICANDO SE FUNCIONOU
    print("6. VERIFICAÇÃO FINAL:")
    print("   Usuários originais:")
    print(f"      {usuario1.exibir()}")
    print(f"      {usuario2.exibir()}")
    print()
    print("   Usuários recriados do JSON:")
    for usuario in usuarios_recriados:
        print(f"      {usuario.exibir()}")
    print()
    
    # 7. TESTANDO IGUALDADE DOS DADOS
    print("7. COMPARANDO DADOS:")
    print(f"   João original ID: {usuario1.id} | João recriado ID: {usuarios_recriados[0].id}")
    print(f"   João original nome: {usuario1.nome} | João recriado nome: {usuarios_recriados[0].nome}")
    print(f"   ✅ Dados são iguais: {usuario1.nome == usuarios_recriados[0].nome}")
    print()
    
    # 8. MOSTRANDO O CONTEÚDO DO ARQUIVO
    print("8. CONTEÚDO DO ARQUIVO usuarios.json:")
    if os.path.exists('usuarios.json'):
        with open('usuarios.json', 'r', encoding='utf-8') as arquivo:
            conteudo = arquivo.read()
        print(conteudo)
    
    print("\n=== FIM DA DEMONSTRAÇÃO ===")

if __name__ == "__main__":
    main()
