# koda examples

A collection of concrete examples across different domains. For a quick start,
see the [README](README.md).

The pattern in every example is the same: a command you'd otherwise retype from
shell history — or a value you'd lose the moment you close the terminal —
becomes a **named, parameterizable, cross-machine** snippet. Recall it by
shortcut or `fzf`, fill in variables at run time, and `koda push` it to every
machine. Several examples below show the plain-shell way alongside the koda way
so the difference is concrete.

## Contents

- [Git](#git)
- [Docker / Kubernetes](#docker--kubernetes)
- [Cloud](#cloud)
- [System ops](#system-ops)
- [Development](#development)
- [Cross-machine](#cross-machine)
- [Local LLM](#local-llm)

---

## Git

**Shorten a verbose git log command — and use it on every machine**

An alias (`alias glog='git log …'`) shortens a command, but only on the machine
whose `.zshrc` you edited, and it can't take arguments. koda adds both:
call-time parameters and one-command sync to every machine.

```bash
# Save once; fill the time window at call time — trailing args become $1, $2, …
# (no -V needed)
koda a "git log --oneline --graph --decorate --all --since=\"\$1\"" -t git -s glog
koda x glog "2 weeks ago"
koda x glog "1 month ago"

koda push        # machine A → publish your snippet library
# koda pull      # machine B → `koda x glog` works at once, no .zshrc edit
```

**Tag the current commit and push it**

Save a one-liner that tags HEAD and pushes the tag in one step. `\$(…)` is
escaped so it runs at exec time; the version is passed as a positional arg.

```bash
koda a "git tag \$1 \$(git rev-parse --short HEAD) && git push origin \$1" -t git -s tag-push
koda x tag-push v1.2.3
```

---

## Docker / Kubernetes

**Capture a container's IP and reuse it immediately**

Pipe `docker inspect` output into koda, then embed the saved value with `$(koda r)`.

```bash
# Without koda: a shell variable works now, but it's gone when you close the
# terminal — the next tab has to re-run docker inspect.
IP=$(docker inspect app | jq -r '.[0].NetworkSettings.IPAddress')
curl http://$IP:3000/healthz

# With koda: the value persists across sessions and tabs.
docker inspect app | jq -r '.[0].NetworkSettings.IPAddress' | koda a -t docker
curl http://$(koda r):3000/healthz
```

**Restart any Kubernetes deployment**

Save a rollout restart command with a named placeholder for the service.

```bash
koda a "kubectl rollout restart deployment/\${svc} -n production" -t k8s -s k8s-restart
koda x k8s-restart -V svc=api-gateway
```

**Port-forward to any service**

Save a kubectl port-forward template; supply service and port at call time.

```bash
koda a "kubectl port-forward svc/\${svc} \${port}:80 -n production" -t k8s -s pf
koda x pf -V svc=api -V port=8080   # one -V per named value
```

**Tail error logs from any deployment**

Save a kubectl log pipeline and run it against any service.

```bash
koda a "kubectl logs deploy/\${svc} --tail=200 | grep ERROR" -t k8s -s k8s-errors
koda x k8s-errors -V svc=api
```

**Pass service names at call time (no placeholder needed)**

Save the bare command once. Trailing args are appended like a shell alias, or
fill `$1`/`"$@"` if the body references them — no `-V` required. Use `--` before
option-like args, and `-n` to preview the resolved command without running it.

```bash
koda a "docker compose up -d" -t docker -s dcu
koda x dcu                  # → docker compose up -d
koda x dcu llama-server     # → docker compose up -d llama-server
koda x dcu -- --build       # -- guards option-like args
koda x dcu -n llama-server  # preview only, nothing runs
```

**Chain saved commands into a group**

A body made only of `@<ref>` lines runs each referenced entry in sequence
(cycles are detected; nesting is capped at 10 levels).

```bash
koda a "docker compose down"    -t docker -s dcd
koda a "docker compose logs -f" -t docker -s dcl

printf '@dcd\n@dcu\n@dcl\n' | koda a -t docker -s restart
koda x restart      # runs dcd, then dcu, then dcl, in order
koda x restart -n   # preview each child command without running
```

---

## Cloud

**Sync a build artifact to any S3 bucket**

Save an `aws s3 sync` command and swap the bucket name at call time.

```bash
koda a "aws s3 sync ./dist s3://\${bucket}/app/ --delete --profile prod" -t aws -s s3-sync
koda x s3-sync -V bucket=my-staging-frontend
```

**Start an SSM session on any EC2 instance**

Save the SSM command with the instance ID as a positional placeholder.

```bash
koda a "aws ssm start-session --target \$1 --region ap-northeast-1" -t aws -s ssm
koda x ssm -V i-0abc1234567def890
```

**Save a generated instance ID and reuse it**

Pipe the ID from `aws ec2 run-instances` into koda, then pass it to follow-up commands.

```bash
# Without koda: the ID lives in a shell variable — gone in the next shell.
ID=$(aws ec2 run-instances ... | jq -r '.Instances[0].InstanceId')

# With koda: saved by name, still there tomorrow in a fresh terminal.
aws ec2 run-instances ... | jq -r '.Instances[0].InstanceId' | koda a -t aws -s new-instance
koda x ssm -V $(koda r new-instance)
```

---

## System ops

**Capture a container's dynamic port and reuse it immediately**

A container started with `-P` gets a random host port. Capture it once and embed it across follow-up commands.

```bash
# Start a container and save the randomly assigned host port
docker run -d -P --name web nginx
docker port web 80/tcp | cut -d: -f2 | koda a -t docker -s web-port

# Hit the container from any command — no repeated docker port query
curl http://localhost:$(koda r web-port)/
open http://localhost:$(koda r web-port)/admin
```

**SSH into ephemeral instances with a flag-heavy command**

Ephemeral instances (spot workers, CI runners) don't belong in `.ssh/config`. Save the full command with all flags and substitute the IP at call time.

```bash
koda a "ssh -i ~/.ssh/prod.pem -o StrictHostKeyChecking=no ec2-user@\$1" -t ssh -s ec2
koda x ec2 -V 10.0.1.42
koda x ec2 -V 10.0.1.55
```

**Sync a local directory to a remote server**

Save an rsync command with a named host placeholder.

```bash
koda a "rsync -avz --progress ./dist deploy@\${host}:/var/www/html/" -t deploy -s rsync-deploy
koda x rsync-deploy -V host=prod.example.com
```

**Create a dated backup on every run**

Escape `\$(date)` so it expands at exec time, not at save time.

```bash
koda a "tar czf ~/backups/src-\$(date +%Y%m%d-%H%M).tar.gz ./src" -t backup -s backup
koda x backup   # creates src-20260505-1430.tar.gz each time
```

**Pick a saved host with fzf and substitute it into a command**

Register IP addresses with a `host` tag. Use `koda p -r -t host` to pick one interactively and pass it as a variable into any command template. Or save the full command per host and use `koda p -x` to pick and run in one step.

```bash
# Register IP addresses once
koda a "10.0.1.10" -t host -s web-1
koda a "10.0.1.11" -t host -s web-2
koda a "10.0.1.20" -t host -s db-1
koda a "10.0.1.30" -t host -s bastion
```

**Pattern A — template + pick**: save a command once with `$1`, pick the IP at run time.

```bash
# Save a long command template once
koda a "ssh -i ~/.ssh/prod.pem ec2-user@\$1 'sudo journalctl -u app -n 100 -f'" -t ssh -s taillog

# Open fzf filtered to the host tag, pick a host, run the command
koda x taillog -V $(koda p -r -t host)
```

`koda p -r -t host` opens fzf showing only `host` entries; selecting one prints the IP, which `-V` passes as `$1`.

**Pattern B — one entry per host, pick and exec**: save the full command for each host, then use `koda p -x` to pick and execute in one step.

```bash
# Save the full command for each host
koda a "ssh -i ~/.ssh/prod.pem ec2-user@10.0.1.10 'sudo journalctl -u app -n 100 -f'" -t ssh -s web-1-log
koda a "ssh -i ~/.ssh/prod.pem ec2-user@10.0.1.11 'sudo journalctl -u app -n 100 -f'" -t ssh -s web-2-log
koda a "ssh -i ~/.ssh/prod.pem ec2-user@10.0.1.30 'sudo journalctl -u app -n 100 -f'" -t ssh -s bastion-log

# Pick from the ssh entries and execute immediately
koda p -x -t ssh
```

`koda p -x -t ssh` opens fzf pre-filtered to the `ssh` tag; pressing Enter executes the selected entry directly.

---

## Development

**Open a dashboard for any environment**

Save dashboard URLs for each environment under the same tag, then pick one with fzf.

```bash
koda a "https://grafana.internal/d/prod/main"    -t url,prod    -s grafana-prod
koda a "https://grafana.internal/d/staging/main" -t url,staging -s grafana-staging
koda a "https://grafana.internal/d/dev/main"     -t url,dev     -s grafana-dev

# Open directly by shortcut
xdg-open $(koda r grafana-prod)

# Or pick from all url entries interactively
xdg-open $(koda p -r -t url)
```

**Connect to a database in any environment**

Save connection strings for each environment and pick one with fzf.

```bash
koda a "psql postgres://admin@db.prod.internal:5432/myapp"    -t db,prod    -s db-prod
koda a "psql postgres://admin@db.staging.internal:5432/myapp" -t db,staging -s db-staging
koda a "psql postgres://admin@db.dev.internal:5432/myapp"     -t db,dev     -s db-dev

# Connect to a specific environment
koda x db-prod

# Or pick interactively
koda p -x -t db
```

**Convert video with a saved ffmpeg preset**

Save an ffmpeg encode command with source and output as positional placeholders.

```bash
koda a "ffmpeg -i \$1 -vcodec libx264 -crf 23 \$2" -t media -s h264
koda x h264 -V input.mov,output.mp4
```

**Query a local LLM from the terminal**

Save a curl-based request template via heredoc; supply the prompt at call time.

```bash
koda a -t llm -s gen <<'EOF'
curl -sS http://localhost:11434/api/generate \
  -d '{"model":"llama3","prompt":"$1","stream":false}' | jq -r .response
EOF
koda x gen -V "Explain HTTP/2 server push"
```

`-V` splits a positional value on commas, so wrap a prompt that contains a comma in CSV quotes: `-V '"Compare TCP, UDP and QUIC"'`. The prompt is pasted into the command as plain text before the shell runs, so a quote character (`'` or `"`) in it breaks the command.

**Append a saved entry to a project file**

Store a reusable multi-line fragment and stream it directly into a file with `koda r`.

```bash
koda a -t infra -s pybase <<'EOF'
FROM python:3.12-slim
RUN pip install uv
WORKDIR /app
EOF
koda r pybase >> Dockerfile
```

---

## Cross-machine

The vault (`~/.local/share/koda`) is itself a git repository, so `koda push` commits and
pushes the vault and `koda pull` pulls and reconciles it. The examples below
assume the one-time setup in [Git sync](docs/sync.md#setup) is done
(`koda push`, then `git -C ~/.local/share/koda remote add origin <url>`, then
`koda push` again).

**Share your public SSH key across machines**

Save the key on machine A, push it, then pull and retrieve it on any other machine.

```bash
# Machine A
koda a "$(cat ~/.ssh/id_ed25519.pub)" -t ssh -s pubkey
koda push

# Machine B
koda pull
koda r pubkey   # paste into authorized_keys or GitHub
```

**Keep reusable commands in sync across machines**

Build a library of entries on one machine and make them available everywhere via Git sync.

```bash
# Machine A — build the library
koda a "kubectl rollout restart deployment/\${svc} -n production" -t k8s -s k8s-restart
koda a "aws ssm start-session --target \$1 --region ap-northeast-1" -t aws -s ssm
koda push

# Machine B — pull, review once, then run
koda pull
koda edit k8s-restart              # pulled entries start unreviewed; reviewing trusts it
koda x k8s-restart -V svc=worker
```

Without the `koda edit` step, `koda x` asks for confirmation before running an entry that came from the remote — see [Remote trust boundary](docs/sync.md#remote-trust-boundary).

---

## Local LLM

**Query a llama.cpp server from the terminal**

llama.cpp exposes an OpenAI-compatible API at `http://localhost:8080`. Save the curl invocation once and supply the prompt at call time.

```bash
koda a -t llm -s llm <<'EOF'
curl -sS http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d "{\"model\": \"llama3\", \"messages\": [{\"role\": \"user\", \"content\": \"$1\"}], \"stream\": false}" \
  | jq -r '.choices[0].message.content'
EOF

koda x llm -V "What is the time complexity of quicksort?"
koda x llm -V "Summarize the last git commit"
koda x llm -V '"Compare TCP, UDP and QUIC"'   # CSV-quote a prompt that contains a comma
```
