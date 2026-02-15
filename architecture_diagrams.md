# SmartTubeMate Architecture Diagrams

## Current Architecture Diagram

```mermaid
graph TB
    Client[Client Browser]
    
    subgraph "Single FastAPI Instance"
        API[FastAPI Application]
        GlobalState[Global State<br/>chatbot: None<br/>conversation: None]
        WS[WebSocket Handler]
        
        API --> GlobalState
        WS --> GlobalState
    end
    
    subgraph "Database Layer"
        PG[(PostgreSQL<br/>Metadata)]
        Chroma[(Chroma Vector DB<br/>Local Files)]
    end
    
    subgraph "Local File System"
        Audio[./app/yt_audios/]
        Transcripts[./app/transcriptions/]
        ChromaFiles[./app/database/]
    end
    
    subgraph "Processing Pipeline - BLOCKING"
        Pipeline[YouTube Pipeline<br/>Download → Transcribe → Ingest]
        Pipeline -.Blocks API.-> API
    end
    
    subgraph "Models"
        LLM[Google Gemini<br/>Singleton]
        Embed[HuggingFace Embeddings<br/>Loaded per request]
        Whisper[Faster-Whisper<br/>Loaded per transcription]
    end
    
    Client -->|HTTP/WebSocket| API
    API --> PG
    API --> Chroma
    API --> LLM
    API --> Embed
    Pipeline --> Audio
    Pipeline --> Transcripts
    Pipeline --> Whisper
    Pipeline --> Chroma
    Chroma --> ChromaFiles
    
    style GlobalState fill:#ff6b6b
    style Pipeline fill:#ff6b6b
    style Chroma fill:#ff6b6b
    style Audio fill:#ff6b6b
    style Transcripts fill:#ff6b6b
```

## Optimized Architecture - Simple View (Free Services)

```mermaid
graph TB
    Client[Client Browser]
    LB[Load Balancer<br/>Nginx/HAProxy]
    
    subgraph "API Layer - Horizontal Scaling"
        API1[FastAPI Instance 1<br/>Stateless]
        API2[FastAPI Instance 2<br/>Stateless]
        APIN[FastAPI Instance N<br/>Stateless]
    end
    
    subgraph "Data Layer"
        Redis[(Redis Cluster<br/>Cache & Sessions)]
        PG[(PostgreSQL<br/>Primary + Replicas)]
        VectorDB[(Vector DB<br/>Managed Service)]
    end
    
    subgraph "Message Queue"
        MQ[RabbitMQ/Kafka/SQS]
        Workers[Background Workers<br/>Auto-scaling]
    end
    
    subgraph "Storage Layer"
        S3[Object Storage<br/>S3/GCS<br/>Audio, Transcripts]
    end
    
    Client --> LB
    LB --> API1
    LB --> API2
    LB --> APIN
    
    API1 --> Redis
    API1 --> PG
    API1 --> VectorDB
    API2 --> Redis
    API2 --> PG
    API2 --> VectorDB
    APIN --> Redis
    APIN --> PG
    APIN --> VectorDB
    
    API1 --> MQ
    API2 --> MQ
    APIN --> MQ
    
    MQ --> Workers
    Workers --> S3
    Workers --> VectorDB
    Workers --> PG
    
    style API1 fill:#51cf66
    style API2 fill:#51cf66
    style APIN fill:#51cf66
    style Redis fill:#51cf66
    style VectorDB fill:#51cf66
    style MQ fill:#51cf66
    style S3 fill:#51cf66
```

## Optimized Architecture - Detailed View

```mermaid
graph TB
    Client[Client Browser]
    CDN[CDN/Edge<br/>CloudFlare/CloudFront]
    LB[Load Balancer<br/>Nginx/ALB<br/>SSL, WebSocket, Health Checks]
    
    subgraph "API Pods - Kubernetes"
        Pod1[FastAPI Pod 1<br/>┌─────────────┐<br/>│ API Layer    │<br/>│ WebSocket    │<br/>│ Stateless    │<br/>└─────────────┘]
        Pod2[FastAPI Pod 2<br/>┌─────────────┐<br/>│ API Layer    │<br/>│ WebSocket    │<br/>│ Stateless    │<br/>└─────────────┘]
        PodN[FastAPI Pod N<br/>┌─────────────┐<br/>│ API Layer    │<br/>│ WebSocket    │<br/>│ Stateless    │<br/>└─────────────┘]
    end
    
    subgraph "Cache Layer"
        Redis[(Redis Cluster<br/>Sessions, Cache,<br/>Rate Limiting, Pub/Sub)]
    end
    
    subgraph "Database Layer"
        PGPrimary[(PostgreSQL Primary<br/>Write Operations)]
        PGReplica1[(PostgreSQL Replica 1<br/>Read Operations)]
        PGReplica2[(PostgreSQL Replica 2<br/>Read Operations)]
    end
    
    subgraph "Vector Database - Free"
        VectorDB[(Self-Hosted Vector DB<br/>Chroma/Qdrant/Weaviate<br/>Free - Open Source)]
    end
    
    subgraph "Message Queue Layer - Free"
        MQ[RabbitMQ - Free<br/>┌─────────────────────┐<br/>│ video-download-queue │<br/>│ transcription-queue  │<br/>│ ingestion-queue      │<br/>│ retry-queue          │<br/>└─────────────────────┘]
    end
    
    subgraph "Worker Pools - Auto-scaling"
        WorkerPool1[Worker Pool 1<br/>Download, Transcribe, Ingest]
        WorkerPool2[Worker Pool 2<br/>Download, Transcribe, Ingest]
        WorkerPoolN[Worker Pool N<br/>Download, Transcribe, Ingest]
    end
    
    subgraph "Object Storage - Free"
        MinIO[MinIO - Free<br/>S3-Compatible<br/>or Cloudflare R2 Free<br/>┌─────────────────────┐<br/>│ audio-files/         │<br/>│ transcripts/         │<br/>│ model-cache/         │<br/>│ backups/             │<br/>└─────────────────────┘]
    end
    
    subgraph "Model Serving"
        ModelCache[Model Cache<br/>Embedding Models<br/>Whisper Models<br/>LLM API]
    end
    
    subgraph "Monitoring & Observability"
        Monitor[Prometheus + Grafana<br/>ELK Stack<br/>Jaeger/Zipkin<br/>Sentry]
    end
    
    Client --> CDN
    CDN --> LB
    LB --> Pod1
    LB --> Pod2
    LB --> PodN
    
    Pod1 --> Redis
    Pod1 --> PGPrimary
    Pod1 --> PGReplica1
    Pod1 --> VectorDB
    Pod2 --> Redis
    Pod2 --> PGPrimary
    Pod2 --> PGReplica2
    Pod2 --> VectorDB
    PodN --> Redis
    PodN --> PGPrimary
    PodN --> PGReplica1
    PodN --> VectorDB
    
    Pod1 --> MQ
    Pod2 --> MQ
    PodN --> MQ
    
    MQ --> WorkerPool1
    MQ --> WorkerPool2
    MQ --> WorkerPoolN
    
    WorkerPool1 --> MinIO
    WorkerPool1 --> VectorDB
    WorkerPool1 --> PGPrimary
    WorkerPool2 --> MinIO
    WorkerPool2 --> VectorDB
    WorkerPool2 --> PGPrimary
    WorkerPoolN --> MinIO
    WorkerPoolN --> VectorDB
    WorkerPoolN --> PGPrimary
    
    WorkerPool1 --> ModelCache
    WorkerPool2 --> ModelCache
    WorkerPoolN --> ModelCache
    
    Pod1 -.Metrics.-> Monitor
    Pod2 -.Metrics.-> Monitor
    PodN -.Metrics.-> Monitor
    WorkerPool1 -.Metrics.-> Monitor
    WorkerPool2 -.Metrics.-> Monitor
    WorkerPoolN -.Metrics.-> Monitor
    
    style Pod1 fill:#51cf66
    style Pod2 fill:#51cf66
    style PodN fill:#51cf66
    style Redis fill:#4dabf7
    style VectorDB fill:#4dabf7
    style MQ fill:#ffd43b
    style S3 fill:#ffd43b
    style Monitor fill:#ff8787
```

## Data Flow - Current vs Optimized

### Current Data Flow (Synchronous)
```mermaid
sequenceDiagram
    participant User
    participant API
    participant DB
    participant Pipeline
    participant VectorDB
    
    User->>API: POST /update_channel
    API->>Pipeline: Start Processing (BLOCKS)
    Pipeline->>Pipeline: Download Audio (30s-2min)
    Pipeline->>Pipeline: Transcribe (1-5min)
    Pipeline->>VectorDB: Ingest (10-30s)
    Pipeline-->>API: Complete (2-7min total)
    API-->>User: Response (User waited 2-7min)
    
    Note over API: API is blocked during processing
```

### Optimized Data Flow (Asynchronous)
```mermaid
sequenceDiagram
    participant User
    participant API
    participant Queue
    participant Worker
    participant S3
    participant VectorDB
    participant DB
    
    User->>API: POST /update_channel
    API->>DB: Store job status
    API->>Queue: Enqueue job
    API-->>User: 202 Accepted (immediate)
    
    Queue->>Worker: Dequeue job
    Worker->>Worker: Download Audio
    Worker->>S3: Upload audio
    Worker->>DB: Update status
    Worker->>Queue: Enqueue transcription
    
    Queue->>Worker: Dequeue transcription
    Worker->>S3: Download audio
    Worker->>Worker: Transcribe
    Worker->>S3: Upload transcript
    Worker->>DB: Update status
    Worker->>Queue: Enqueue ingestion
    
    Queue->>Worker: Dequeue ingestion
    Worker->>S3: Download transcript
    Worker->>VectorDB: Ingest
    Worker->>DB: Update status: Complete
    
    Note over API: API remains responsive
    Note over Worker: Processing happens in background
```

## WebSocket Architecture - Current vs Optimized

### Current WebSocket (Single Instance)
```mermaid
graph LR
    Client1[Client 1] -->|WS| Server[Single FastAPI<br/>Global chatbot]
    Client2[Client 2] -->|WS| Server
    Client3[Client 3] -->|WS| Server
    
    Server --> GlobalState[Global State<br/>chatbot: None]
    
    style Server fill:#ff6b6b
    style GlobalState fill:#ff6b6b
```

### Optimized WebSocket (Distributed)
```mermaid
graph TB
    Client1[Client 1] -->|WS| LB[Load Balancer<br/>Sticky Sessions]
    Client2[Client 2] -->|WS| LB
    Client3[Client 3] -->|WS| LB
    
    LB --> Pod1[API Pod 1]
    LB --> Pod2[API Pod 2]
    LB --> PodN[API Pod N]
    
    Pod1 --> Redis[(Redis Pub/Sub)]
    Pod2 --> Redis
    PodN --> Redis
    
    Pod1 -.Broadcast.-> Redis
    Redis -.Broadcast.-> Pod2
    Redis -.Broadcast.-> PodN
    
    style Pod1 fill:#51cf66
    style Pod2 fill:#51cf66
    style PodN fill:#51cf66
    style Redis fill:#4dabf7
```

## Scaling Bottlenecks Visualization

```mermaid
mindmap
  root((Scaling<br/>Bottlenecks))
    Critical Issues
      Global State
        Single chatbot instance
        Race conditions
        No isolation
      Synchronous Processing
        Blocks API
        No async tasks
        Timeout risks
    High Priority
      Database Connections
        No pooling
        Connection exhaustion
      Local Vector DB
        File-based
        No horizontal scaling
      File Storage
        Local filesystem
        No redundancy
    Medium Priority
      Model Loading
        Per-request loading
        No caching
      No Caching
        Repeated queries
        Slow responses
      WebSocket Scaling
        Single instance
        No distribution
    Low Priority
      Monitoring
        Basic logging only
        No metrics
```

## Solution Architecture

```mermaid
mindmap
  root((Optimization<br/>Solutions))
    Architecture
      Stateless Design
        Remove global state
        Per-request instances
        Redis sessions
      Horizontal Scaling
        Multiple API instances
        Load balancer
        Auto-scaling
    Infrastructure
      Message Queue
        Background workers
        Retry mechanisms
        Priority queues
      Managed Services
        Vector DB cloud
        Object storage
        Database replicas
    Performance
      Caching
        Redis cache
        Response caching
        Query result cache
      Connection Pooling
        Database pools
        Efficient connections
    Observability
      Monitoring
        Prometheus metrics
        Grafana dashboards
      Logging
        Centralized logs
        ELK stack
      Tracing
        Distributed tracing
        Performance insights
```

