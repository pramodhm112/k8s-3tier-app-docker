# Step-by-Step Guide: KodeKloud Playground Deployment

This guide walks you through everything from start to finish. There are two phases:

**Phase 1** happens on your local machine (or any machine with Docker) — you build the images and push them to Docker Hub.

**Phase 2** happens inside the KodeKloud Playground — you pull the images from Docker Hub and deploy them to Kubernetes.

---

## Prerequisites

Before you begin, make sure you have:

1. A **Docker Hub account** — sign up free at https://hub.docker.com
2. **Docker** installed on your local machine — https://docs.docker.com/get-docker/
3. **Git** installed — https://git-scm.com/downloads
4. A **KodeKloud Playground** session — CKA/CKAD or Kubernetes playground with multiple clusters

---

## PHASE 1: Build & Push Images (Your Local Machine)

### Step 1 — Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/k8s-taskmanager.git
cd k8s-taskmanager
```

If you haven't pushed the repo to GitHub yet, do that first:

```bash
# Inside the project directory
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/k8s-taskmanager.git
git push -u origin main
```

### Step 2 — Login to Docker Hub

```bash
docker login
# Enter your Docker Hub username and password (or access token)
```

If you prefer using an access token instead of your password (recommended), create one at Docker Hub → Account Settings → Security → New Access Token.

### Step 3 — Build All 3 Docker Images

Replace `YOUR_DOCKERHUB_USERNAME` with your actual Docker Hub username in every command below. For example, if your username is `pramodh123`, the image would be `pramodh123/taskmanager-backend:v1`.

```bash
# Build the database image
docker build -t YOUR_DOCKERHUB_USERNAME/taskmanager-database:v1 ./src/database/

# Build the backend image
docker build -t YOUR_DOCKERHUB_USERNAME/taskmanager-backend:v1 ./src/backend/

# Build the frontend image
docker build -t YOUR_DOCKERHUB_USERNAME/taskmanager-frontend:v1 ./src/frontend/
```

Verify all 3 images were built:

```bash
docker images | grep taskmanager
```

You should see something like:

```
YOUR_DOCKERHUB_USERNAME/taskmanager-backend    v1    abc123    2 minutes ago    155MB
YOUR_DOCKERHUB_USERNAME/taskmanager-frontend   v1    def456    1 minute ago     43MB
YOUR_DOCKERHUB_USERNAME/taskmanager-database   v1    ghi789    30 seconds ago   240MB
```

### Step 4 — Push All 3 Images to Docker Hub

```bash
docker push YOUR_DOCKERHUB_USERNAME/taskmanager-database:v1
docker push YOUR_DOCKERHUB_USERNAME/taskmanager-backend:v1
docker push YOUR_DOCKERHUB_USERNAME/taskmanager-frontend:v1
```

Each push takes about 30–60 seconds depending on your internet speed. When done, verify by visiting `https://hub.docker.com/u/YOUR_DOCKERHUB_USERNAME` — you should see 3 new repositories.

**Phase 1 is complete.** Your images are now publicly available on Docker Hub. The Kubernetes cluster will pull them from there.

---

## PHASE 2: Deploy to Kubernetes (KodeKloud Playground)

### Step 5 — Open the KodeKloud Playground

1. Go to KodeKloud and start a Kubernetes playground
2. You'll land on the **student-node** terminal
3. Confirm you're on the right context:

```bash
# Check available clusters
kubectl config get-contexts

# Switch to cluster1 if not already (the 3-node cluster)
kubectl config use-context cluster1
```

Verify you can see the cluster nodes:

```bash
kubectl get nodes
```

You should see 1 control-plane + 2 worker nodes.

### Step 6 — Clone the Repository on the Student Node

```bash
git clone https://github.com/YOUR_USERNAME/k8s-taskmanager.git
cd k8s-taskmanager
```

### Step 7 — Replace the Docker Hub Username in All Manifests

This single command replaces `DOCKERHUB_USER` with your actual Docker Hub username in every YAML file:

```bash
sed -i "s|DOCKERHUB_USER|YOUR_DOCKERHUB_USERNAME|g" k8s/*.yaml
```

Verify the replacement worked:

```bash
grep "image:" k8s/*.yaml
```

You should see your Docker Hub username in every image line, like:

```
k8s/04-db-deployment.yaml:          image: pramodh123/taskmanager-database:v1
k8s/05-backend-deployment.yaml:     image: pramodh123/taskmanager-backend:v1
k8s/06-frontend-deployment.yaml:    image: pramodh123/taskmanager-frontend:v1
```

### Step 8 — Deploy Everything to Kubernetes

Apply the manifests in order. The numbered filenames ensure correct sequencing:

```bash
# 1. Create the namespace
kubectl apply -f k8s/01-namespace.yaml

# 2. Create database secret
kubectl apply -f k8s/02-db-secret.yaml

# 3. Create persistent storage
kubectl apply -f k8s/03-db-pvc.yaml

# 4. Deploy PostgreSQL and wait for it
kubectl apply -f k8s/04-db-deployment.yaml
echo "Waiting for database..."
kubectl wait --for=condition=Ready pod -l tier=database -n taskmanager --timeout=120s

# 5. Deploy the Flask backend and wait
kubectl apply -f k8s/05-backend-deployment.yaml
echo "Waiting for backend..."
kubectl wait --for=condition=Ready pod -l tier=backend -n taskmanager --timeout=120s

# 6. Deploy the Nginx frontend and wait
kubectl apply -f k8s/06-frontend-deployment.yaml
echo "Waiting for frontend..."
kubectl wait --for=condition=Ready pod -l tier=frontend -n taskmanager --timeout=60s

# 7. Apply network policies
kubectl apply -f k8s/07-network-policies.yaml
```

Or if you want to apply everything at once (simpler but doesn't wait between tiers):

```bash
kubectl apply -f k8s/
```

### Step 9 — Verify the Deployment

Check that all 5 pods are running (1 database + 2 backend + 2 frontend):

```bash
kubectl get pods -n taskmanager -o wide
```

Expected output:

```
NAME                        READY   STATUS    RESTARTS   AGE
postgres-xxxxx              1/1     Running   0          2m
backend-xxxxx-aaaaa         1/1     Running   0          90s
backend-xxxxx-bbbbb         1/1     Running   0          90s
frontend-xxxxx-ccccc        1/1     Running   0          60s
frontend-xxxxx-ddddd        1/1     Running   0          60s
```

Check services:

```bash
kubectl get svc -n taskmanager
```

Expected:

```
NAME               TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)
postgres-service   ClusterIP   10.x.x.x       <none>        5432/TCP
backend-service    ClusterIP   10.x.x.x       <none>        5000/TCP
frontend-service   NodePort    10.x.x.x       <none>        80:30080/TCP
```

If any pod is not running, check what's wrong:

```bash
# See events
kubectl describe pod <POD_NAME> -n taskmanager

# See logs
kubectl logs <POD_NAME> -n taskmanager
```

### Step 10 — Set Up Port Forwarding

Since the student-node is not a cluster node, you need port-forwarding to access the app:

```bash
kubectl port-forward svc/frontend-service -n taskmanager 30080:80 --address=0.0.0.0 &
```

This runs in the background. Verify it's working:

```bash
curl http://localhost:30080/api/health
```

You should see:

```json
{"database":"connected","service":"task-manager-api","status":"healthy"}
```

### Step 11 — Access the App in Your Browser

1. Click the **"View Port"** button in the KodeKloud terminal
2. Enter **30080** as the port number
3. Click **"Open Port"**

You'll get a URL like `https://30080-port-xxxx.labs.kodekloud.com/` — the Task Manager dashboard loads with 5 sample tasks, stat cards, and a health status bar at the bottom.

### Step 12 — Test the API (Optional)

```bash
# List all tasks
curl http://localhost:30080/api/tasks | python3 -m json.tool

# Create a new task
curl -X POST http://localhost:30080/api/tasks \
  -H "Content-Type: application/json" \
  -d '{"title":"Deployed via CI/CD!","priority":"high"}'

# Get stats
curl http://localhost:30080/api/stats

# Update a task status
curl -X PUT http://localhost:30080/api/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"status":"completed"}'

# Delete a task
curl -X DELETE http://localhost:30080/api/tasks/6
```

---

## Cleanup

When you're done, remove everything:

```bash
# Stop port-forward
kill %1 2>/dev/null

# Delete everything
kubectl delete namespace taskmanager
```

---

## Troubleshooting

### Pod stuck in `ImagePullBackOff`

This means the cluster can't pull your image from Docker Hub. Common causes:

1. **Typo in image name** — check with `kubectl describe pod <POD> -n taskmanager | grep Image`
2. **Image not pushed** — go to `hub.docker.com/u/YOUR_USERNAME` and verify the repos exist
3. **Image is private** — make sure the repos are public on Docker Hub, or create an imagePullSecret

### Pod stuck in `CrashLoopBackOff`

The container starts but keeps crashing:

```bash
kubectl logs <POD_NAME> -n taskmanager
kubectl logs <POD_NAME> -n taskmanager --previous
```

For the backend, the most common cause is the database not being ready yet. Wait 30 seconds and the backend will retry.

### `connection refused` when curling

Make sure the port-forward is running:

```bash
# Check if it's running
jobs

# If not, restart it
kubectl port-forward svc/frontend-service -n taskmanager 30080:80 --address=0.0.0.0 &
```

### All pods running but 502 Bad Gateway in browser

The frontend (Nginx) can't reach the backend. Check the backend is healthy:

```bash
kubectl logs -l tier=backend -n taskmanager
kubectl exec -it deploy/backend -n taskmanager -- python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:5000/api/health').read())"
```

---

## Quick Reference Commands

```bash
# See everything
kubectl get all -n taskmanager

# Watch pods in real-time
kubectl get pods -n taskmanager -w

# See which images are running
kubectl get pods -n taskmanager -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\n"}{end}'

# Shell into a pod
kubectl exec -it deploy/backend -n taskmanager -- sh
kubectl exec -it deploy/postgres -n taskmanager -- psql -U taskuser -d taskdb

# Scale replicas
kubectl scale deployment backend -n taskmanager --replicas=4

# Restart a deployment (pulls latest image if imagePullPolicy=Always)
kubectl rollout restart deployment backend -n taskmanager
```
