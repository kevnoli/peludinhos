<img src="web/src/assets/logo.png" width="72" height="72" alt="">

# Peludinhos | Causa Animal

Webapp para a **Peludinhos | Causa Animal** (@peludinhos.causaanimal): o **animal** vira o registro central — status, linha do tempo, vaquinhas e prestação de contas — em vez de ficar perdido no canal do WhatsApp.

O frontend Vue usa a [API FastAPI com Postgres](api/README.md). A instalação no servidor e o ensaio de restauração estão no [runbook de deploy](deploy/README.md).

## Rodando

Requer Node 22+ e [pnpm](https://pnpm.io) 10. O toolchain é o [Vite+](https://viteplus.dev) (`vite-plus`, CLI `vp`), instalado como dependência do projeto; não precisa do `vp` global.

```bash
cd web
pnpm install && pnpm dev
```

Abra o endereço que aparecer (normalmente http://localhost:5173). O servidor escuta na rede local, então dá para abrir no celular.
A configuração do banco, das migrações e do servidor de desenvolvimento está no [README da API](api/README.md).

| Script | O quê |
| --- | --- |
| `pnpm dev` | `vp dev`, servidor de desenvolvimento |
| `pnpm dev:https` | mesmo servidor em HTTPS (certificado autoassinado), para testar no celular: o menu de compartilhar só existe em HTTPS |
| `pnpm build` | `vue-tsc` + `vp build` (saída em `web/dist`) |
| `pnpm preview` | `vp preview` do build |
| `pnpm check` | `vp check` (Oxfmt + Oxlint) + `vue-tsc` |
| `pnpm typecheck` | só `vue-tsc` |
| `pnpm deploy:site` | executa o deploy Compose no host configurado |

Notas sobre o toolchain:

- `web/pnpm-workspace.yaml` faz `vite` e `vitest` apontarem para as versões que vêm no `vite-plus` (Vite 8.3.8 / Vitest 5.1.1). Ao atualizar o `vite-plus`, ajuste essas versões conforme `pnpm exec vp toolchain`.
- O type checker embutido no `vp check` (tsrs) ainda não entende SFCs `.vue`, então está desligado no `vite.config.ts` e o `vue-tsc` faz a checagem de tipos.
- O TypeScript está fixado em 5.9 porque o `vue-tsc` ainda não suporta o TypeScript 7.

### Publicação

O app está em **https://peludinhos.myaddr.io** até o grupo escolher um domínio próprio. O [runbook](deploy/README.md) descreve a configuração do Compose atrás de um proxy reverso, os backups e a mudança para o próprio domínio.

### Login admin

Gere um convite no CLI da API com `python -m app.cli invite` e envie o link: quem abrir cria a própria conta de admin (nome, e-mail e senha). O link vale por 24 horas e para uma conta só. Depois, entre com o e-mail e a senha cadastrados. Como admin você pode:

- adicionar registros na linha do tempo (botão laranja `+` na página do animal, ou "Registro rápido" no Admin), com foto opcional redimensionada no navegador (~1600px) e mudança de status;
- registrar despesas, concluir ou reabrir vaquinhas, ver os LTs (dados privados) e editar a chave Pix e o contato de adoção.

## Telas

| Rota | O quê |
| --- | --- |
| `/` | Lista de animais com filtro por status (`?status=available` etc.) e busca |
| `/animais/:slug` | Detalhe: fotos, características, linha do tempo, pedidos de ajuda, gastos com o animal, Pix |
| `/bazar` · `/bazar/:slug` | Bazar: itens à venda e página do item com "Tenho interesse" (WhatsApp) |
| `/animais/:slug/card` | Card "Adote o/a …" 1080×1350 gerado em canvas, com baixar/compartilhar |
| `/ajude` | Vaquinhas e pedidos (transporte, LT, ração, medicação), abertos/concluídos |
| `/prestacao-de-contas/:mes?` | Prestação de contas mensal: totais, gastos por categoria, resumo pet, lançamentos |
| `/entrar`, `/admin` | Login e painel admin |

## Estrutura (`web/src`)

```
types/models.ts      modelos da API (snake_case, datas ISO, dinheiro em centavos)
services/api.ts      cliente HTTP usado pelas telas
stores/              Pinia: auth e settings (Pix/contato)
lib/                 formatação pt-BR, rótulos, resize de imagem, card de adoção, retratos placeholder
components/, views/  UI (mobile-first)
```

## Marca

Paleta: verde `#4F7F52`, laranja `#F28C28`, marrom `#3F2A1F`, creme `#FFF3E6`, mancha `#F8D2A8`, rosa `#E8577A`. Fontes (Google Fonts): Fredoka (títulos), Pacifico (destaques), Nunito (texto). Logo em `web/src/assets/logo.png` (256px; troque pelo original de 640px quando quiser) e favicon em `web/public/favicon.png`.

As fotos dos animais no mock são retratos cartoon gerados em canvas; nomes vêm dos posts, o resto (datas, valores, telefones, chave Pix) é inventado.

## Licença

O código está sob a licença [MIT](LICENSE).

A marca não está: o nome Peludinhos, os logos em `docs/brand/` e a identidade visual em `docs/identidade-visual.png` pertencem ao grupo Peludinhos, com todos os direitos reservados. Eles estão aqui com permissão do grupo, só para que o app rode como está. Se for usar o código em outro projeto, troque o nome e os logos pelos seus.
