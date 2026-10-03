"""
locustfile.py
--------------
Load test per the project spec: 50 users, 5/sec spawn rate, 2 minutes.
Run against the ACTUALLY DEPLOYED API (not mocked), per the spec's
explicit instruction. NOT executed in this sandbox: no `locust` package
(no network to install it) and no live server to point it at.

Usage (once you have a running server + locust installed):
    locust -f locustfile.py --headless -u 50 -r 5 -t 2m --host http://localhost:8000 \
        --csv=evaluation_results/loadtest

That --csv flag is what produces the requests/sec, avg/median/p95/p99
latency, and failure-rate numbers the spec asks for -- Locust writes
those directly, so there's no need to hand-compute them.
"""
import os
from locust import HttpUser, task, between

SAMPLE_TRANSCRIPT_PATH = os.path.join(
    os.path.dirname(__file__), "sample_data", "sample_transcript.txt"
)


class RequirementGenieUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def health_check(self):
        self.client.get("/")

    @task(1)
    def generate_brd(self):
        if not os.path.exists(SAMPLE_TRANSCRIPT_PATH):
            return  # sample fixture not present; skip this task iteration
        with open(SAMPLE_TRANSCRIPT_PATH, "rb") as f:
            self.client.post(
                "/requirement-genie/generate",
                data={
                    "client_name": "LoadTestClient",
                    "project_name": f"LoadTest_{self.environment.runner.user_count if self.environment.runner else 'na'}",
                    "domain": "Pharma",
                },
                files={"transcript_file": ("sample_transcript.txt", f, "text/plain")},
            )
