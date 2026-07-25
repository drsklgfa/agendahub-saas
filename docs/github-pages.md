# Showcase no GitHub Pages

O diretório `showcase/` contém uma demonstração visual estática. Ela não substitui a aplicação real e não armazena dados.

## Publicar usando somente o GitHub

1. Envie o projeto para um repositório.
2. Em **Settings → Pages**, selecione **GitHub Actions** como origem.
3. Execute o workflow **GitHub Pages Showcase** ou faça um push que altere `showcase/`.

O workflow publica exclusivamente os arquivos estáticos do showcase. Nenhum banco, segredo ou serviço externo é necessário.
