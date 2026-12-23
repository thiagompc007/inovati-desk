# Inovati Desk

Acesso remoto próprio, baseado no [RustDesk](https://github.com/rustdesk/rustdesk) 1.5.5: tela remota,
transferência de arquivos e acesso de administrador, passando pelo servidor da empresa.

| Pasta | O que é |
|---|---|
| `servidor/` | Instalação na VPS (Docker) |
| `marca/` | Nome, servidor, chave pública e ícone |
| `ferramentas/aplicar_marca.py` | Aplica a marca sobre o código oficial do RustDesk |
| `.github/workflows/` | Compila o programa para Windows 64 bits |
| `testes/testar_servidor.py` | Confere o servidor de ponta a ponta |

## 1. Servidor

Precisa de uma VPS Linux com Docker e de um domínio (registro A) apontando para ela.

1. Copie a pasta `servidor/` para a VPS, por exemplo em `/opt/inovatidesk`.
2. Rode `sudo bash instalar.sh remoto.suaempresa.com.br`.
3. No painel do provedor, libere TCP 21115, 21116, 21117 e UDP 21116.
4. Faça backup da pasta `dados`. O arquivo `id_ed25519` é a chave privada e nunca sai do servidor e do backup.
5. Deste computador, confira:

```
python testes/testar_servidor.py remoto.suaempresa.com.br CHAVE_PUBLICA
```

Prefira domínio a IP: se a VPS mudar, basta alterar o DNS e restaurar a pasta `dados`. Com IP embutido, seria
preciso trocar o programa em todos os clientes.

## 2. Programa

1. Preencha `servidor` e `chave_publica` em `marca/config.json`. O `site` é opcional.
2. Troque `marca/icones/icone.png` (quadrado, 256 px ou mais). Um `logo.png` ao lado aparece no topo da tela.
3. No GitHub: Actions > Compilar Windows > Run workflow. O resultado fica em Artifacts.

Saem dois arquivos com o mesmo conteúdo:

- `InovatiDesk.exe`: atendimento avulso. O cliente abre, passa o ID e a senha temporária.
- `InovatiDesk-install.exe`: acesso fixo. Abre direto na instalação.

## 3. Uso

**Avulso.** Para mexer em janelas de administrador, peça a elevação pela barra da sessão. O cliente aceita o aviso do
Windows, ou você informa um usuário administrador.

**Fixo.** Instalado, o programa roda como serviço do Windows: alcança a tela de login e os avisos de administrador
(UAC) e volta sozinho depois de reiniciar. Defina uma senha permanente em Configurações > Segurança.

**Arquivos.** Na tela inicial, informe o ID e escolha a transferência de arquivos, ou use a barra da sessão.

## 4. Segurança

- Instale o acesso fixo só com autorização do cliente por escrito, de preferência no contrato.
- Use uma senha permanente longa e diferente em cada máquina, guardada em um cofre de senhas.
- Ative a autenticação em duas etapas nas máquinas fixas (Configurações > Segurança).
- Remova o programa quando o contrato terminar.
- Esta base não tem painel central nem log de auditoria no servidor.

## 5. Licença

O RustDesk usa a AGPL-3.0, e este projeto também. Quem recebe o programa tem direito ao código-fonte desta versão:
mantenha este repositório acessível a essas pessoas. O programa mostra o endereço em Configurações > Sobre.

## Atualizar para outra versão do RustDesk

Mude `rustdesk_versao` e `rustdesk_commit` em `marca/config.json`, e `VERSION` e `RUSTDESK_COMMIT` no workflow. Compare
o workflow com o `flutter-build.yml` oficial da nova versão. Se um trecho do código mudou, `aplicar_marca.py` para e
mostra qual.
