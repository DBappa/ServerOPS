"""Dynamic sample log generator for demos."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict
from uuid import uuid4


def generate_dynamic_samples(repo_root: Path, date_text: str) -> Dict[str, str]:
    """Rewrite sample logs with a fresh coherent incident and return generated IDs."""
    run_id = uuid4().hex[:8].upper()
    correlation_id = "DYN-%s" % run_id
    case_id = "CASE-%s" % run_id[:4]
    process_id = "PROC-%s" % run_id[4:]
    date_value = datetime.strptime(date_text, "%Y-%m-%d")
    appian_date = date_value.strftime("%Y-%m-%d")
    nodematrix_date = date_value.strftime("%d/%b/%Y")
    provider_latency = 25000 + int(run_id[:2], 16)
    appian_node = "app%02d" % ((int(run_id[2:4], 16) % 5) + 1)
    pega_node = "pega%02d" % ((int(run_id[4:6], 16) % 5) + 1)

    _write(
        repo_root / "samples" / "appian" / "app.log",
        [
            '%s 10:14:40.000 INFO [server=appian-1 host=%s thread=Appian-Exec-1] caseId=CASE-OLD processId=PROC-100 corrId=OLD-001 service=OrderEntry api=submitOrder msg="outside window startup completed"'
            % (appian_date, appian_node),
            '%s 10:15:00.010 DEBUG [server=appian-1 host=%s thread=Appian-Exec-6] caseId=%s processId=%s corrId=%s service=OrderEntry api=submitOrder msg="dynamic request variables bound for run %s"'
            % (appian_date, appian_node, case_id, process_id, correlation_id, run_id),
            '%s 10:15:00.114 ERROR [server=appian-1 host=%s thread=Appian-Exec-7] caseId=%s processId=%s corrId=%s service=OrderEntry api=submitOrder errorCode=APP-%s exception=ProcessSubmitException tags=ui,order msg="submitOrder failed after downstream error for run %s"'
            % (appian_date, appian_node, case_id, process_id, correlation_id, run_id[:3], run_id),
            '%s 10:15:00.200 INFO [server=appian-1 host=%s thread=Appian-Exec-7] caseId=%s processId=%s corrId=%s service=OrderEntry api=submitOrder msg="marked dynamic case for retry notification"'
            % (appian_date, appian_node, case_id, process_id, correlation_id),
            '%s 10:15:20.000 WARNING [server=appian-1 host=%s thread=Appian-Exec-8] caseId=CASE-77 processId=PROC-777 corrId=GAP-777 service=OrderEntry api=submitOrder errorCode=APP-WARN tags=order msg="user saw slow response without downstream confirmation"'
            % (appian_date, appian_node),
            '%s 10:15:50.000 INFO [server=appian-1 host=%s thread=Appian-Exec-9] caseId=CASE-NOISE processId=PROC-NOISE corrId=NOISE-1 service=Search api=findOrders msg="periodic cache refresh finished"'
            % (appian_date, appian_node),
        ],
    )

    _write(
        repo_root / "samples" / "pega" / "pega.log",
        [
            '%sT10:14:55.000|INFO|host=%s server=pega-srv-1 thread=PegaRULES-1 case=CASE-OLD process=PROC-100 corr=OLD-001 service=CaseRouting api=routeCase message="outside window health poll"'
            % (appian_date, pega_node),
            '%sT10:15:00.480|ERROR|host=%s server=pega-srv-1 thread=PegaRULES-11 case=%s process=%s corr=%s service=CaseRouting api=routeCase error=PEGA-%s exception=RuleExecutionException tags=case,routing message="dynamic case routing exception after Appian handoff"'
            % (appian_date, pega_node, case_id, process_id, correlation_id, run_id[:4]),
            '%sT10:15:00.700|INFO|host=%s server=pega-srv-1 thread=PegaRULES-11 case=%s process=%s corr=%s service=CaseRouting api=routeCase tags=case message="dynamic handoff payload sent to Mule"'
            % (appian_date, pega_node, case_id, process_id, correlation_id),
            '%sT10:15:22.000|TRACE|host=%s server=pega-srv-1 thread=PegaRULES-12 case=CASE-77 process=PROC-777 corr=GAP-777 service=CaseRouting api=routeCase message="gap transaction trace details"'
            % (appian_date, pega_node),
            '%sT10:15:55.000|INFO|host=%s server=pega-srv-1 thread=PegaRULES-13 case=CASE-NOISE process=PROC-NOISE corr=NOISE-2 service=CustomerLookup api=getProfile message="far informational noise"'
            % (appian_date, pega_node),
        ],
    )

    _write(
        repo_root / "samples" / "mule" / "mule.log",
        [
            '%s 10:15:00,900 [MuleFlow-42] CRITICAL host=mule01 server=mule-a service=PaymentGateway api=chargeCard correlationId=%s caseId=%s processId=%s errorCode=MULE-TIMEOUT exception=SocketTimeoutException tags=payment,timeout msg="timeout calling payment API after %sms for run %s"'
            % (appian_date, correlation_id, case_id, process_id, provider_latency, run_id),
            '%s 10:15:01,100 [MuleFlow-42] INFO host=mule01 server=mule-a service=PaymentGateway api=chargeCard correlationId=%s caseId=%s processId=%s tags=payment msg="retry policy exhausted for dynamic payment provider call"'
            % (appian_date, correlation_id, case_id, process_id),
            '%s 10:15:21,000 [MuleFlow-77] ERROR host=mule02 server=mule-b service=InventoryGateway api=reserveStock correlationId=GAP-777 caseId=CASE-77 processId=PROC-777 errorCode=MULE-INV-409 exception=InventoryConflictException tags=inventory msg="inventory reservation failed without Pega warning evidence"'
            % appian_date,
        ],
    )

    _write(
        repo_root / "samples" / "fluentd" / "fluentd.log",
        [
            '%sT10:15:02 {"level":"ERROR","host":"fluent01","server":"fluentd-forwarder-a","thread":"fluent-worker-2","caseId":"%s","processId":"%s","corr":"%s","service":"log-forwarder","api":"forward-payment-error","exception":"BufferFlushException","errorCode":"FLUENT-%s","tags":["forwarder","payment"],"message":"forwarded dynamic Mule payment timeout to central sink"}'
            % (appian_date, case_id, process_id, correlation_id, run_id[:4]),
            '%sT10:15:03 {"level":"INFO","host":"fluent01","server":"fluentd-forwarder-a","thread":"fluent-worker-2","caseId":"%s","processId":"%s","corr":"%s","service":"log-forwarder","api":"forward-payment-error","tags":["forwarder"],"message":"flush completed after retry"}'
            % (appian_date, case_id, process_id, correlation_id),
        ],
    )

    _write(
        repo_root / "samples" / "nodematrix" / "nodematrix.log",
        [
            '%s:10:15:03 node-a ERROR server=nodepool-1 thread=node-http-15 case=%s process=%s corr=%s service=PaymentProvider api=/payments/charge code=HTTP-504 exception=GatewayTimeout tags=edge,payment msg="provider edge returned 504 to Mule client for run %s"'
            % (nodematrix_date, case_id, process_id, correlation_id, run_id),
            '%s:10:15:04 node-a INFO server=nodepool-1 thread=node-http-15 case=%s process=%s corr=%s service=PaymentProvider api=/payments/charge tags=edge msg="connection closed after timeout response"'
            % (nodematrix_date, case_id, process_id, correlation_id),
        ],
    )

    return {
        "run_id": run_id,
        "correlation_id": correlation_id,
        "case_id": case_id,
        "process_id": process_id,
    }


def _write(path: Path, lines: list) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
