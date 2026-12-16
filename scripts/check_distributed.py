"""Recette du Compose final avec deux PDF fictifs et panne temporaire de Generation."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
from time import monotonic

import httpx


def compose(*args, stdin=None):
    result = subprocess.run(["docker", "compose", *args], input=stdin, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"Échec Docker Compose {args[0]} (code {result.returncode}).")
    return result.stdout.strip()


def main():
    credentials = dict(line.split("=", 1) for line in Path(".env.demo-accounts").read_text().splitlines())
    origin = "http://127.0.0.1:" + os.getenv("FINAL_FRONTEND_PORT", "8080")
    with httpx.Client(base_url=origin + "/api/v1/", trust_env=False, timeout=150) as api, ExitStack() as clean:
        def login(role):
            result = api.post("auth/login", json={"email": credentials[role+"_EMAIL"],
                                                 "password": credentials[role+"_PASSWORD"]})
            return {"Authorization": "Bearer " + result.raise_for_status().json()["access_token"]}

        def measured(label, path, headers, body):
            start = monotonic()
            response = api.post(path, headers=headers, json=body)
            print(f"{label}: HTTP {response.status_code}, {monotonic()-start:.3f} s", flush=True)
            return response.raise_for_status().json()

        def remove(path, headers):
            api.delete(path, headers=headers).raise_for_status()

        student, admin = login("STUDENT"), login("ADMIN")
        cid = api.post("conversations", headers=student, json={"title": "Recette technique"}).raise_for_status().json()["conversation_id"]
        convo = f"conversations/{cid}"
        clean.callback(remove, convo, student)
        messages = convo + "/messages"
        for corpus, collection, actor, filename, question, word in [
            ("UNIVERSITY", "university/documents", admin, "guide-universitaire.pdf",
             "À quelle heure ouvre la bibliothèque le lundi ?", "neuf"),
            ("PERSONAL", "me/documents", student, "cours-personnel.pdf",
             "Que conserve la réplication sur des serveurs distincts ?", "copie")
        ]:
            pdf = (Path("docs/demo") / filename).read_bytes()
            start = monotonic()
            upload = api.post(collection, headers=actor, files={"file": (filename, pdf, "application/pdf")})
            doc = upload.raise_for_status().json()
            clean.callback(remove, collection + "/" + doc["document_id"], actor)
            print(f"Index {corpus}: {monotonic()-start:.3f} s, {doc['chunk_count']} passages", flush=True)
            query = {"question": question, "scope": corpus, "document_ids": [doc["document_id"]]}
            hits = measured("Recherche "+corpus, "search", student, query)["passages"]
            assert hits and hits[0]["page_number"] == 1
            turn = measured("RAG "+corpus, messages, student, query)
            answer = turn["messages"][1]
            assert answer["outcome"] == "answered" and answer["citations"][0]["document_id"] == doc["document_id"]
            assert word in answer["text"].lower() or (word == "neuf" and "9" in answer["text"])
            print(answer["text"], filename, "page", answer["citations"][0]["page_number"], flush=True)

        # Chronométrer l'appel réseau au service de génération depuis la Gateway, hors docker exec.
        probe = ("import httpx,json,sys,time; body=json.load(sys.stdin); t=time.monotonic(); "
                 "r=httpx.post('http://generation:8003/internal/v1/generate',json=body,timeout=50); "
                 "r.raise_for_status(); print(round(time.monotonic()-t,3))")
        print("Génération interne (s):", compose("exec","-T","gateway","python","-c",probe,
              stdin=json.dumps({"question": question, "passages": hits})), flush=True)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda i: measured(f"Recherche concurrente {i}", "search", student, query), [1,2]))

        off_topic = query | {"question": "Quelle est la masse de Neptune ?"}
        empty = measured("Hors sujet", messages, student, off_topic)
        assert empty["messages"][1]["outcome"] == "no_context"
        before = api.get(messages, headers=student).raise_for_status().json()
        try:
            compose("stop", "generation")
            start = monotonic()
            failed = api.post(messages, headers=student, json=query)
            print(f"Generation arrêtée: HTTP {failed.status_code} en {monotonic()-start:.3f} s", flush=True)
            assert failed.status_code == 503 and failed.json()["error"]["request_id"]
            assert api.get(messages, headers=student).raise_for_status().json() == before
            assert measured("Recherche pendant panne", "search", student, query)["passages"]
            health = ("import httpx; "
                      "print([httpx.get(url).status_code for url in ['http://gateway:8000/health',"
                      "'http://ingestion:8001/health','http://retrieval:8002/health','http://qdrant:6333/readyz']])")
            print("Sondes Gateway, Ingestion, Retrieval, Qdrant:", compose("exec","-T","gateway","python","-c",health))
        finally:
            compose("up", "-d", "--no-build", "--wait", "generation")
        restored = measured("RAG après reprise", messages, student, query)
        assert restored["messages"][1]["outcome"] == "answered"
        print("Panne et reprise vérifiées, historique cohérent.")


if __name__ == "__main__":
    main()
