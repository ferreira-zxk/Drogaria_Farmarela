# Licenças de terceiros — Drogarias Farmarela

Levantamento do que o site usa e não foi criado pelo próprio projeto,
com a licença de cada item. Revisado em 23/11/2026.

| Item | Onde é usado | Origem | Licença | O que a licença exige |
|---|---|---|---|---|
| Fonte **Baloo 2** | Títulos | Fontsource `@fontsource/baloo-2` 5.3.0 (projeto EkType/Baloo2) | SIL Open Font License 1.1 | Manter o arquivo de licença junto das fontes (`public/assets/fonts/OFL-Baloo2.txt`). Uso comercial e em sites é permitido. Não vender a fonte isoladamente. |
| Fonte **Nunito Sans** | Textos | Fontsource `@fontsource/nunito-sans` 5.3.0 (projeto Fonthausen/NunitoSans) | SIL Open Font License 1.1 | Idem (`public/assets/fonts/OFL-NunitoSans.txt`). |
| Ícones de linha (Facebook, localização, busca, telefone, relógio, mensagem, check e os ícones da barra lateral no mesmo estilo) | Cabeçalho, rodapé, barra lateral, páginas Contato e Serviços | Desenhados a partir do **Feather Icons** 4.29 (alguns copiados com pequenos ajustes) | MIT | Manter o aviso de copyright e de permissão abaixo junto do código. |
| Ícone do WhatsApp | Botões de WhatsApp | Desenho derivado do **Simple Icons** | CC0 1.0 (domínio público) | Nada quanto ao desenho. A **marca** WhatsApp é da Meta: use o ícone só para levar ao WhatsApp, sem distorcer, conforme as diretrizes de marca do WhatsApp. |
| Marcas Instagram e Facebook | Botões de redes sociais | Marcas da Meta | Uso de marca | Usar só como link para o perfil da farmácia, sem sugerir parceria ou patrocínio. |
| Mapa incorporado | Páginas Início e Contato | Google Maps (link oficial "Incorporar um mapa") | Termos de Serviço Adicionais do Google Maps/Google Earth | Usar o código de incorporação oficial, sem esconder a marca nem os termos do Google. O mapa só carrega depois do consentimento do visitante (banner de cookies). |
| Emojis (🧴 💊 ❤️ etc.) | Categorias e textos | Fonte de emojis do aparelho de quem visita | — | O site só envia o caractere; o desenho vem do sistema do visitante. |
| Imagem Docker `php:8.3-apache` | Servidor no Render | Imagem oficial do PHP (Debian + Apache) | PHP License 3.01, Apache License 2.0 e licenças dos pacotes do Debian | Nada a fazer para usar; as licenças acompanham a imagem. |
| PostgreSQL | Banco de dados | Render (gerenciado) | PostgreSQL License | Nada a fazer para usar. |

## O que é do próprio projeto

- **Código PHP, JavaScript e CSS:** escrito para este projeto. O site não
  inclui bibliotecas de terceiros (não há `composer.json` nem `package.json`).
- **Ilustrações dos produtos** (`public/assets/img/produtos/*.svg`): desenhos
  simples feitos para o projeto, sem material de terceiros.
- **Logo da Drogarias Farmarela** (`public/assets/icons/logo-*.png` e favicons):
  arte enviada pela farmácia. O original está em `docs/logo-fonte-original.jpg`.
  Se o logo foi feito por um designer ou por uma ferramenta de IA, vale guardar
  a autorização ou os termos de uso que garantem à farmácia o direito sobre ele.

## Atenção: fotos de produtos que você adicionar

Fotos de produtos tiradas do site do fabricante, de lojas online ou do Google
Imagens são protegidas por direito autoral, e as embalagens trazem marcas de
terceiros. Para uma demonstração interna o risco é baixo; para o site público:

1. tire as fotos dos produtos na própria loja, **ou**
2. peça ao distribuidor/fabricante o material de divulgação para revendedores
   (muitos fornecem, com autorização de uso), **ou**
3. use bancos de imagens com licença clara (ex.: fotos próprias ou de banco
   pago, guardando o comprovante da licença).

Mostrar a embalagem de um produto que a farmácia realmente vende, para
anunciá-lo, é prática comum do varejo, mas a foto em si precisa ter origem
autorizada.

---

## Texto da licença MIT do Feather Icons

The MIT License (MIT)

Copyright (c) 2013-2023 Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## SIL Open Font License 1.1

Os textos completos estão em `public/assets/fonts/OFL-Baloo2.txt` e
`public/assets/fonts/OFL-NunitoSans.txt`.
