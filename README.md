# CySEC / MiFID II Compliance Automation Platform

A B2B compliance automation system for CySEC-regulated brokers.

## Architecture

*   **Ingestion**: Python-based file watcher and API for audio/text ingestion.
*   **Core**: AI Engine using local OpenAI Whisper (STT) and local LLM (Analysis).
*   **Storage**: MinIO (Data Lake) + PostgreSQL (Metadata) + Immutable Ledger.
*   **Dashboard**: Internal web app for compliance officers.

## Directory Structure

*   `ingestion/`: Service for ingesting communications.
*   `core/`: Main AI engine and orchestration logic.
*   `storage/`: Database schemas and storage configurations.
*   `dashboard/`: Web frontend and BFF.

## Setup

(Instructions to be added)
