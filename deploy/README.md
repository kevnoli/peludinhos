# Deploy da Peludinhos

O Compose executa Postgres, FastAPI e nginx. API e banco ficam na rede interna. O nginx publica a porta usada pelo OpenResty. Os dois contêineres da aplicação usam o mesmo build do frontend. O nginx comprime o texto (gzip) e envia os cabeçalhos de segurança de [nginx-headers.conf](nginx-headers.conf), mais a CSP das páginas de [nginx-page-headers.conf](nginx-page-headers.conf); o proxy reverso não precisa repeti-los. A documentação interativa da API (`/api/docs`) fica desligada em produção.

## Preparar o servidor

Reserve cerca de 1 GB de RAM e 10 GB de disco mais espaço para as fotos. Num contêiner LXC do Proxmox, habilite `nesting=1,keyctl=1` para o Docker. Use Docker Engine 25 ou mais novo (o do Debian 13 serve), Docker Compose v2.24 ou mais novo, Bash, `flock`, `rsync` e `restic` no host. Os comandos abaixo rodam como root no servidor, na raiz do checkout.

Monte o diretório de segredos de fora do servidor (no Proxmox, um mount point com `backup=0`) e deixe o UID 10001 gravar nele. Monte um disco para a cópia local dos backups e restrinja o seu acesso ao operador. No arquivo `.env` da raiz (modo `0600`), use atribuições de shell adequadas também ao Compose:

```sh
PELUDINHOS_DATA_DIR=/srv/peludinhos
PELUDINHOS_SECRET_DIR=/run/peludinhos-secrets
PELUDINHOS_DB_PASSWORD=SUBSTITUIR_POR_HEX_ALEATORIO
PELUDINHOS_PUBLIC_BASE_URL=https://peludinhos.myaddr.io
PELUDINHOS_LISTEN_IP=IP_DO_SERVIDOR
PELUDINHOS_HTTP_PORT=8080
PELUDINHOS_EDGE_IP=IP_DO_OPENRESTY
PELUDINHOS_BACKUP_DIR=/mnt/backup-local/peludinhos
PELUDINHOS_RESTIC_ENV_FILE=/run/peludinhos-secrets/restic-admin.env
PELUDINHOS_ERASURE_ENV_FILE=/run/peludinhos-secrets/restic-erasures.env
```

Gere uma senha do banco com `openssl rand -hex 32`, pois ela também faz parte da URL de conexão. Use `PELUDINHOS_ENV_FILE` para escolher outro arquivo. Obtenha a chave mestre antes de abrir o serviço. Em uma instalação nova, gere-a uma vez e guarde uma cópia separada, junto com a senha do repositório restic, no gerenciador de senhas.

```sh
docker compose build api web
docker compose run --rm --no-deps api python -m app.cli generate-secret
bash deploy/ops.sh deploy
docker compose exec api python -m app.cli invite   # envie o link: vale 24 h, para uma conta
```

O deploy aplica as migrações antes de trocar os serviços e mantém os arquivos com hash do build anterior. Se houver migração pendente, ele antes grava um dump do banco em `PELUDINHOS_BACKUP_DIR` (ou `PELUDINHOS_DATA_DIR`), como `pre-deploy-<data>.dump`, porque migrações não voltam sozinhas. A cópia do `index.html` para o preview de links é feita no mesmo build. A partir do checkout de deploy, `pnpm deploy:site` em `web/` executa o mesmo comando.

### Servidor pequeno: build em outra máquina

Com pouca memória (1 GB), o servidor não consegue construir as imagens. Nesse caso, publique de uma máquina de desenvolvimento com [ship.sh](ship.sh), que entra no servidor por SSH. Crie `deploy/ship.env` (ignorado pelo git):

```sh
PELUDINHOS_SHIP_SSH=root@IP_DO_SERVIDOR
PELUDINHOS_SHIP_EXEC="pct exec ID_DO_CONTAINER --"   # só se o app roda num contêiner do Proxmox e o SSH chega ao host
PELUDINHOS_SHIP_DIR=/opt/peludinhos
PELUDINHOS_SHIP_URL=https://peludinhos-teste.example.com
```

`deploy/ship.sh` publica o `origin/main` (ou `deploy/ship.sh <commit>`, que precisa estar na `main`). O script constrói as imagens a partir do commit, e não da cópia de trabalho, com o commit como release. Antes de reiniciar qualquer coisa, ele marca as imagens em uso como `rollback-<commit>`, envia as novas e confere que o servidor tem exatamente essas imagens. Depois copia os arquivos e roda `ops.sh deploy --prebuilt`, que faz o dump antes de migrações pendentes. Por fim, confere que o endereço público responde com o novo commit em `/api/monitoring/health`. Para voltar: `deploy/ship.sh rollback rollback-<commit>` (ou `bash deploy/ops.sh rollback <tag>` no servidor). O rollback não desfaz migrações; para isso, restaure o dump.

Configure o vhost do proxy reverso (OpenResty ou nginx) com [openresty-location.conf](openresty-location.conf). Um endereço antigo usa [openresty-redirect.conf](openresty-redirect.conf). Com um nome do [myaddr](https://myaddr.tools), agende a atualização do IP com [myaddr.sh](myaddr.sh) no host que guarda a chave: o myaddr desativa um IP sem atualização por 90 dias e libera o nome após 120 (veja o monitoramento abaixo). A porta publicada no servidor deve aceitar tráfego do proxy. No domínio de produção, configure o proxy da Cloudflare com TLS Full (strict). No vhost TLS, use `real_ip_header CF-Connecting-IP` com `set_real_ip_from` para as [faixas IPv4 e IPv6 publicadas pela Cloudflare](https://www.cloudflare.com/ips/). O nginx do Compose confia no endereço do OpenResty em `PELUDINHOS_EDGE_IP` e o uvicorn confia no IP fixo desse nginx. Se o subnet padrão `172.29.97.0/24` conflitar com outra rede, ajuste `PELUDINHOS_PROXY_SUBNET`, `PELUDINHOS_DYNAMIC_RANGE` e `PELUDINHOS_WEB_IP` juntos. O IP estático do nginx fica fora da faixa dinâmica.

## Backups e restauração

Para uma emergência sem o Kevin, veja [RECUPERACAO.md](RECUPERACAO.md) e o kit de recuperação entregue à administradora.

Configure repositórios B2 do restic separados para o backup noturno e a lista de exclusões. O arquivo de operação do host indica `RESTIC_REPOSITORY`, `RESTIC_ERASURE_REPOSITORY`, `RESTIC_PASSWORD_FILE` e as credenciais B2 que permitem retenção e exclusão. No ambiente da API, aponte `RESTIC_REPOSITORY` para o repositório de exclusões via S3 e use a mesma senha de repositório. Restrinja a chave da API ao prefixo das exclusões e omita `deleteFiles`. A API S3 permite remover os locks por nome sem permissão para excluir as versões dos objetos. Configure a expiração de versões ocultas no bucket e verifique a retenção no primeiro ensaio B2. [Permissões B2 e S3](https://www.backblaze.com/docs/cloud-storage-map-iam-policies-and-s3-acls-to-backblaze-b2-access-controls)

No arquivo de ambiente da API, acrescente:

```sh
PELUDINHOS_ERASURE_UPLOAD_CMD="restic backup --host peludinhos --tag erasures"
```

Agende `bash deploy/ops.sh nightly` no cron do servidor. O comando faz o dump, captura as duas pastas de mídia, envia a cópia criptografada ao B2 e roda a manutenção. A cópia local e os snapshots expiram após 30 dias, com o último snapshot `erasures` preservado. Configure também 30 dias de retenção para o vzdump. Confira que o primeiro ciclo cria os snapshots `nightly` e `erasures`.

Para ensaiar a restauração, use outro servidor ou um projeto Compose separado, com volume de banco novo e pastas de mídia vazias. Monte a chave mestre guardada à parte, construa as imagens e rode `bash deploy/ops.sh restore [snapshot]`. O comando carrega a base e a mídia, reaplica o snapshot de exclusões mais recente, invalida as sessões e reconcilia os arquivos. Revise com a administradora as fotos retiradas desde o snapshot e suba o serviço para o ensaio. Verifique CPF mascarado e revelação autorizada, um termo assinado, fotos públicas e privadas, e a ausência de pessoas apagadas.

## Monitoramento

Os erros e a disponibilidade ficam num [GlitchTip](https://glitchtip.com) (compatível com o Sentry). É opcional: sem as variáveis abaixo, nada é enviado.

No GlitchTip, crie dois projetos, um para a API (Python/FastAPI) e um para o site (Vue), e acrescente ao `.env`:

```sh
PELUDINHOS_SENTRY_DSN=https://CHAVE@glitchtip.example.com/1
PELUDINHOS_WEB_SENTRY_DSN=https://CHAVE@glitchtip.example.com/2
PELUDINHOS_HEARTBEAT_URL=https://glitchtip.example.com/api/0/organizations/ORG/heartbeat_check/ID/
PELUDINHOS_TLS_HEARTBEAT_URL=https://glitchtip.example.com/api/0/organizations/ORG/heartbeat_check/ID2/
PELUDINHOS_TLS_HOSTS="peludinhos-teste.example.com antigo.example.com"   # opcional; padrão: o nome de PELUDINHOS_PUBLIC_BASE_URL
```

Além dos erros, os avisos e erros que a API registra com o `logging` do Python vão para os Logs do GlitchTip (um erro também abre um issue). Os logs de nível info e os acessos do nginx ficam só no `docker logs`, que o Compose limita a 3 arquivos de 10 MB por contêiner.

O navegador não fala com o GlitchTip: o site envia os erros para `/api/monitoring/envelope`, e a API os repassa ao projeto do site. Basta que o servidor alcance o GlitchTip, sem mudar a CSP. Nenhum dado de pessoas sai do app: os relatórios não levam usuário, cookies, corpo das requisições, query strings, parâmetros SQL nem variáveis locais. Construa as imagens com `--build-arg PELUDINHOS_RELEASE=$(git rev-parse --short HEAD)` para que cada erro mostre o commit em produção.

Nos monitores de disponibilidade do GlitchTip, crie:

- um GET para `https://peludinhos-teste.example.com/api/monitoring/health`, que responde `{"status":"ok","release":"<commit>"}` quando a API e o banco estão de pé;
- um GET para a página inicial, que passa pelo proxy reverso e pelo nginx;
- um **Heartbeat** para o backup noturno, com intervalo de 2 horas. O GlitchTip não aceita intervalos acima de cerca de 9 horas, então o backup não avisa direto: cada `ops.sh nightly` bem-sucedido marca a hora, e `bash deploy/ops.sh heartbeat`, agendado de hora em hora no cron, faz o check-in só enquanto o último backup bom tiver menos de 25 horas. O host precisa do `curl`;
- um **Heartbeat** de 2 horas para os certificados: `bash deploy/ops.sh tls-heartbeat`, de hora em hora no cron, conecta em cada nome de `PELUDINHOS_TLS_HOSTS` pela porta 443, como um visitante, e faz o check-in só se todos os certificados forem válidos por mais 14 dias. Uma renovação que falhar avisa duas semanas antes de o site quebrar. O host precisa do `openssl`;
- com myaddr, um **Heartbeat** de 2 horas para a atualização do IP. No host que guarda a chave, crie `/etc/default/peludinhos-myaddr` com `MYADDR_KEY_FILE`, `MYADDR_IP` (o IP público por onde os visitantes entram) e `MYADDR_HEARTBEAT_URL`, e agende `myaddr.sh update` a cada 6 horas e `myaddr.sh heartbeat` de hora em hora. O check-in só acontece enquanto a última atualização boa tiver menos de 25 horas, então uma falha isolada não avisa, mas um dia inteiro sem atualizar, sim.

## Publicar no próprio domínio

Hoje a produção roda em `peludinhos.myaddr.io`, sem Cloudflare, com as variáveis da Cloudflare vazias. Ao mudar de domínio, mantenha o endereço atual com o redirecionamento 301 de [openresty-redirect.conf](openresty-redirect.conf), apontando para o novo domínio, por pelo menos um ano. Links compartilhados no Instagram e no WhatsApp continuam funcionando. O PWA instalado e a sessão ficam presos à origem, então a administradora precisa reinstalar o app e entrar de novo.

Configure `PELUDINHOS_PUBLIC_BASE_URL` para o domínio do grupo e forneça `PELUDINHOS_CLOUDFLARE_ZONE_ID` e `PELUDINHOS_CLOUDFLARE_API_TOKEN` com permissão Cache Purge. Na Cloudflare, habilite cache longo para fotos públicas, sem distinguir a query string, e ignore o cache para `/api/*`, `/animais/*`, `/bazar/*` e os arquivos de controle do PWA. Mantenha o cache de navegador das fotos em uma hora. O app retira o arquivo do nginx e solicita [purge por prefixo](https://developers.cloudflare.com/cache/how-to/purge-cache/purge_by_prefix/) para todas as variantes da foto.

Antes de trocar o DNS público, confira:

- Suíte de privacidade da API e restauração do B2 em um servidor novo.
- Login por senha e sessões persistentes. Confira dois IPs de clientes reais e o descarte de um cabeçalho de IP informado por um cliente direto.
- Instalação e atualização em Chrome para Android e Safari no iPhone, com o nome e ícone certos. A administradora precisa conseguir reabrir o app ainda logada, acessar termo privado e foto privada e sair nos dois aparelhos.
- Retire uma foto pública e confira que WebP, miniatura e JPEG deixam de ser servidos na origem e em uma sessão nova via Cloudflare.
