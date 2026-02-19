# ☸ K8s Task Manager

A **3-tier web application** deployed to Kubernetes with Docker images hosted on Docker Hub.

```
Browser → Nginx (Frontend) → Flask API (Backend) → PostgreSQL (Database)
          Docker Hub image    Docker Hub image       Docker Hub image
          NodePort :30080     ClusterIP :5000        ClusterIP :5432
```

---

## Project Structure

```
k8s-taskmanager/
├── src/                          # Application source code + Dockerfiles
│   ├── backend/
│   │   ├── app.py                # Flask REST API (7 endpoints)
│   │   ├── requirements.txt      # Python dependencies
│   │   ├── Dockerfile            # Multi-stage build
│   │   └── tests/
│   │       └── test_app.py       # Unit tests
│   ├── frontend/
│   │   ├── index.html            # Dashboard (HTML/CSS/JS)
│   │   ├── default.conf          # Nginx reverse proxy config
│   │   └── Dockerfile
│   └── database/
│       ├── init.sql              # Schema + seed data
│       └── Dockerfile
│
├── k8s/                          # Kubernetes manifests (numbered for order)
│   ├── 01-namespace.yaml
│   ├── 02-db-secret.yaml
│   ├── 03-db-pvc.yaml
│   ├── 04-db-deployment.yaml     # PostgreSQL Deployment + Service
│   ├── 05-backend-deployment.yaml# Flask Deployment + Service
│   ├── 06-frontend-deployment.yaml# Nginx Deployment + NodePort
│   └── 07-network-policies.yaml  # Tier isolation
│
├── docs/
│   └── PLAYGROUND-GUIDE.md       # Step-by-step KodeKloud guide
│
├── .gitignore
└── README.md
```

---

## Quick Start

Full details in **[docs/PLAYGROUND-GUIDE.md](docs/PLAYGROUND-GUIDE.md)**.

### Phase 1 — Build & Push (your local machine)

```bash
git clone https://github.com/YOUR_USERNAME/k8s-taskmanager.git
cd k8s-taskmanager

docker login
docker build -t YOUR_DOCKERHUB_USER/taskmanager-database:v1 ./src/database/
docker build -t YOUR_DOCKERHUB_USER/taskmanager-backend:v1  ./src/backend/
docker build -t YOUR_DOCKERHUB_USER/taskmanager-frontend:v1 ./src/frontend/

docker push YOUR_DOCKERHUB_USER/taskmanager-database:v1
docker push YOUR_DOCKERHUB_USER/taskmanager-backend:v1
docker push YOUR_DOCKERHUB_USER/taskmanager-frontend:v1
```

### Phase 2 — Deploy (KodeKloud Playground)

```bash
git clone https://github.com/YOUR_USERNAME/k8s-taskmanager.git
cd k8s-taskmanager

sed -i "s|DOCKERHUB_USER|YOUR_DOCKERHUB_USER|g" k8s/*.yaml
kubectl apply -f k8s/
kubectl wait --for=condition=Ready pod -l app=taskmanager -n taskmanager --timeout=180s

kubectl port-forward svc/frontend-service -n taskmanager 30080:80 --address=0.0.0.0 &
curl http://localhost:30080/api/health
```

Then click **View Port → 30080** in KodeKloud to open the dashboard.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Health check (API + DB) |
| GET | `/api/tasks` | List all tasks |
| POST | `/api/tasks` | Create a task |
| GET | `/api/tasks/:id` | Get one task |
| PUT | `/api/tasks/:id` | Update a task |
| DELETE | `/api/tasks/:id` | Delete a task |
| GET | `/api/stats` | Task statistics |

---

## Cleanup

```bash
kubectl delete namespace taskmanager
```
