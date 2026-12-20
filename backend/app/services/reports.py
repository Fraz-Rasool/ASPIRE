from io import BytesIO
from itertools import pairwise
from uuid import uuid4
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Rect
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import insert

from app.db.business import exports
from app.services.auth import AuthProblem
from app.services.runs import Runs


def build_report(data):
    if not data.get("scenario") or not data["recommendation"]["decision"] or not data["reasoning"]["steps"]:
        raise ValueError("Incomplete report")
    output = BytesIO()
    styles = getSampleStyleSheet()
    story = []

    def line(value, style="BodyText"):
        story.append(Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style]))
        story.append(Spacer(1, 5))

    def section(title):
        line(title, "Heading2")

    def graph(label, value, low, high):
        ratio = min(1, max(0, (value - low) / (high - low)))
        line(label)
        drawing = Drawing(320, 13)
        drawing.add(Rect(0, 3, 310, 5, fillColor=colors.HexColor("#e8e2f4"), strokeColor=None))
        if ratio:
            drawing.add(Rect(0, 3, 310 * ratio, 5, fillColor=colors.HexColor("#4224a9"), strokeColor=None))
        story.append(drawing)

    line("ASPIRE decision intelligence", "Title")
    line("Development fixture — synthetic analysis" if data.get("fixture") else "Analysis report")
    line(f"Run {data['runId']} · {data['completedAt']}")
    section("Recommendation and explanation")
    line(data["recommendation"]["decision"])
    line(data["reasoning"]["summary"])
    if data["recommendation"]["summary"] != data["reasoning"]["summary"]:
        line(data["recommendation"]["summary"])
    for item in data["recommendation"].get("conditions", []):
        line(f"Condition · {item}")
    for item in data["recommendation"].get("nextSteps", []):
        line(f"Next step · {item}")
    if data["evidence"]["limited"]:
        line("Limited evidence. Confidence is capped at 60%.")
    graph(f"Decision confidence {data['confidence']['score']:.0%}", data["confidence"]["score"], 0, 1)
    for name, component in data["confidence"]["components"].items():
        line(f"{name.title()} · {component['score']:.2%}")
    for finding in data["reasoning"]["steps"]:
        line(f"{finding['topic']} · {finding['summary']}")
    section("Analyzed scenario")
    scenario = data["scenario"]
    line(scenario["title"])
    line(scenario["description"])
    for kind in ("assumptions", "constraints"):
        line(kind.title(), "Heading3")
        if not scenario[kind]:
            line("None recorded.")
        for item in scenario[kind]:
            line(f"{item['kind']} · {item['value']}")
    section("Market trend")
    line(f"{data['trend']['label']} · {data['trend']['score']}")
    line(data["trend"]["summary"])
    trend = (data.get("analytics") or {}).get("trend")
    if trend:
        line(f"{trend['metric']} · {trend['unit']}")
        observations = trend["observations"]
        values = [item["observed"] for item in observations if item["observed"] is not None]
        if len(values) > 1:
            low, high = min(values), max(values)
            drawing = Drawing(330, 72)
            drawing.add(Line(3, 5, 323, 5, strokeColor=colors.lightgrey))
            points = [
                (3 + i * 320 / (len(observations) - 1), 8 + 55 * (item["observed"] - low) / (high - low or 1))
                if item["observed"] is not None
                else None
                for i, item in enumerate(observations)
            ]
            for start, end in pairwise(points):
                if start and end:
                    drawing.add(Line(*start, *end, strokeColor=colors.HexColor("#4224a9"), strokeWidth=2))
            story.append(drawing)
        for item in observations:
            line(f"{item['date']} · {item['observed'] if item['observed'] is not None else 'unavailable'}")
    else:
        line("Dated trend observations are unavailable.")
    section("Risk assessment")
    risk = data["risk"]
    graph(f"Overall {risk['level']} ({risk['score']}/100)", risk["score"], 0, 100)
    line(risk["summary"])
    for mitigation in risk.get("mitigations", []):
        line(mitigation)
    for name, category in risk["breakdown"].items():
        graph(f"{name.title()} · {category['level']} ({category['score']}/100)", category["score"], 0, 100)
        for mitigation in category.get("mitigations", []):
            line(mitigation)
    section("Outcome simulation")
    simulation = data["simulation"]
    line(f"{simulation['metric']} · {simulation['horizon']}")
    for case in simulation["cases"]:
        graph(
            f"{case['name']} · {case['value']} {simulation['unit']} · {case['probability']:.0%}",
            case["probability"],
            0,
            1,
        )
    distribution = ((data.get("analytics") or {}).get("simulation") or {}).get("distribution")
    if distribution and distribution["kind"] == "bins" and len(distribution["bins"]) <= 24:
        peak = max((item["count"] for item in distribution["bins"]), default=1) or 1
        for item in distribution["bins"]:
            graph(f"{item['lower']} to {item['upper']} · {item['count']} samples", item["count"], 0, peak)
    elif not distribution:
        line("Detailed distribution data is unavailable.")
    section("Agents, consensus and evidence")
    for agent in data["agents"]:
        line(f"{agent['role'].title()} Agent · {agent['summary']}")
    line(f"Debate rounds · {data['consensus']['rounds']}")
    line(data["consensus"]["summary"])
    for item in ((data.get("analytics") or {}).get("agents") or {}).get("rounds", []):
        line(f"Round {item['round']} · {item['summary']}")
    for source in data["evidence"]["sources"]:
        line(f"{source['id']} · {source['title']}")
        if source.get("publicationDate"):
            line(source["publicationDate"])
        if source.get("url"):
            line(source["url"])
    if story and isinstance(story[-1], Spacer):
        story.pop()

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#564d69"))
        canvas.drawString(
            72, 38, "ASPIRE  /  Development report" if data.get("fixture") else "ASPIRE  /  Analysis report"
        )
        canvas.drawRightString(document.pagesize[0] - 72, 38, f"Page {document.page}")
        canvas.restoreState()

    SimpleDocTemplate(output, title="ASPIRE analysis report").build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )
    return output.getvalue()


async def export_report(run, store, build_report):
    from starlette.concurrency import run_in_threadpool

    repository = Runs(store)
    async with store.db.begin():
        payload = await repository.result(await repository.row(run))
    try:
        data = await run_in_threadpool(build_report, payload)
    except Exception:  # noqa: BLE001 - redact errors at the process or request boundary
        data = b""
    valid_pdf = (
        isinstance(data, bytes)
        and 32 <= len(data) <= 20_000_000
        and data.startswith(b"%PDF-")
        and data.rstrip().endswith(b"%%EOF")
    )
    async with store.db.begin():
        # Recheck after rendering. This lock orders the audit write against a scenario cascade.
        await repository.row(run, lock=True)
        await store.db.execute(
            insert(exports).values(
                id=uuid4(),
                run_id=run,
                owner_id=store.owner,
                created_at=store.clock(),
                status="served" if valid_pdf else "failed",
                version=1,
            )
        )
    if not valid_pdf:
        raise AuthProblem(503, "unavailable")
    return data
