# 🔑 Deployment Configuration & Keys

To run the CySEC Compliance Platform in production, you need to configure the following environment variables.

## 1. Security Keys

### `JWT_SECRET_KEY` (Required)
Used to sign authentication tokens.
- **How to generate**: Run the following command in your terminal:
  ```bash
  openssl rand -hex 32
  ```
- **Example**: `d4c8...`

## 2. Billing (Stripe)

### `STRIPE_SECRET_KEY` (Required for Billing)
Used to manage subscriptions and payments.
- **How to get**:
  1. Log in to [Stripe Dashboard](https://dashboard.stripe.com/).
  2. Go to **Developers** > **API Keys**.
  3. Reveal the **Secret Key** (starts with `sk_test_` or `sk_live_`).

### `STRIPE_PRICE_IDS` (Optional but Recommended)
Mapping for your specific subscription plans.
- Create Products in Stripe (Starter, Professional, Enterprise).
- Copy the **Price ID** (starts with `price_...`) for each.
- **Variables**:
  - `STRIPE_PRICE_STARTER`
  - `STRIPE_PRICE_PRO`
  - `STRIPE_PRICE_ENTERPRISE`

## 3. AI Services

### `WHISPER_MODEL` (Optional)
Size of the Speech-to-Text model.
- **Values**: `tiny`, `base`, `small`, `medium`, `large-v2`
- **Default**: `tiny` (Fastest, less accurate).
- **Recommendation**: `small` or `medium` for production.

### `VLLM_BASE_URL` (Optional)
URL of your LLM inference server (e.g., vLLM or OpenAI-compatible endpoint).
- **Default**: `http://localhost:8000/v1`
- **Note**: If running in Docker Compose, use the service name (e.g., `http://llm-service:8000/v1`).

## 4. How to Run

### Using Docker
1. Create a `.env` file with your keys:
   ```bash
   JWT_SECRET_KEY=your_generated_key
   STRIPE_SECRET_KEY=sk_test_...
   WHISPER_MODEL=small
   ```

2. Build and Run:
   ```bash
   docker build -t compliance-core .
   docker run -p 8000:8000 --env-file .env compliance-core
   ```

### Using Docker Compose (Recommended)
Create a `docker-compose.yml`:
```yaml
version: '3.8'
services:
  web:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data  # Persist uploaded files and DB
    env_file: .env
```
