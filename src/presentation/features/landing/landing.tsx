import Link from "next/link";
import {
  ChartNoAxesCombined,
  Compass,
  Boxes,
  Megaphone,
  ArrowRight,
  ChevronDown,
  ShieldCheck,
  CircleHelp,
  BookOpenCheck,
  ChartSpline,
  AudioLines,
} from "lucide-react";
import { Brand } from "@/presentation/components/shared/brand";
import { OutcomeChart } from "@/presentation/components/shared/outcome-chart";
import { Core } from "@/presentation/components/shared/core";
import { Navigation } from "./navigation";
import { Pipeline } from "./pipeline";
import { AdvisorCard } from "./advisor-card";
import { DecisionPreview } from "./decision-preview";

// Public example mirrors the existing paid-orders demo. No private run is read.
const orders = [
  { kind: "Pessimistic", name: "Pessimistic", value: 80 },
  { kind: "Expected", name: "Expected", value: 140 },
  { kind: "Optimistic", name: "Optimistic", value: 225 },
];
const advisors = [
  {
    icon: Compass,
    role: "CEO Agent",
    specialty: "Strategic fit",
    description: "Looks at the decision against business goals and long-term direction.",
    tone: "strategy",
  },
  {
    icon: ChartNoAxesCombined,
    role: "Finance Agent",
    specialty: "Financial feasibility",
    description: "Examines costs, assumptions and how much room there is for uncertainty.",
    tone: "finance",
  },
  {
    icon: Megaphone,
    role: "Marketing Agent",
    specialty: "Market demand",
    description: "Considers the audience, positioning and what the evidence says about demand.",
    tone: "marketing",
  },
  {
    icon: Boxes,
    role: "Product Agent",
    specialty: "Operational delivery",
    description: "Identifies dependencies, implementation risks and what to pilot first.",
    tone: "product",
  },
] as const;

const questions = [
  {
    question: "Who is ASPIRE for?",
    answer:
      "ASPIRE is a decision-support prototype for students, founders and business teams who want to compare options before committing time or resources.",
  },
  {
    question: "Where does the evidence come from?",
    answer:
      "The analysis is designed to ground its reasoning in project-approved material. It shows the evidence it used and highlights missing information.",
  },
  {
    question: "What does confidence mean?",
    answer:
      "Confidence describes how well the available evidence supports a recommendation. It can change when you update an assumption or add stronger evidence.",
  },
  {
    question: "Does ASPIRE make the decision for me?",
    answer:
      "You make the final decision. ASPIRE organizes the evidence, reveals trade-offs and makes the reasoning available for review.",
  },
];

export function LandingPage({
  authenticated,
  message,
}: {
  authenticated: boolean;
  message?: string;
}) {
  const primaryHref = authenticated ? "/dashboard" : "/register";
  const primaryLabel = authenticated ? "Open dashboard" : "Create an account";

  return (
    <div className="landing">
      <Navigation authenticated={authenticated} />
      <main id="main-content" tabIndex={-1}>
        {message && (
          <p role="status" className="text-center py-4">
            {message}
          </p>
        )}
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="hero-copy">
            <p className="hero-context">
              <AudioLines size={17} aria-hidden="true" />
              Business decision intelligence
            </p>
            <h1 id="landing-title">
              Simulate <span>before you decide.</span>
            </h1>
            <p className="hero-description">
              Explore business scenarios, uncover risks and make informed decisions with autonomous
              AI agents and real-world market evidence.
            </p>
            <div className="hero-actions">
              <Link
                href={authenticated ? "/scenarios/new" : primaryHref}
                className="landing-button"
              >
                Try a Scenario <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <a href="#example" className="landing-button secondary">
                Explore Platform <ChevronDown size={17} aria-hidden="true" />
              </a>
            </div>
          </div>
          <Core />
        </section>
        <div className="landing-width story">
          <section id="example" className="feature-split">
            <div>
              <p className="eyebrow">Illustrative scenario</p>
              <h2>Should a café open a second location?</h2>
              <p>
                Explore a sample brief. Start with the recommendation, then check the evidence and
                see what could change the answer.
              </p>
            </div>
            <DecisionPreview />
          </section>
          <section id="how-it-works">
            <p className="eyebrow">Analysis workflow</p>
            <h2>How ASPIRE works</h2>
            <p>
              Explore the intended workflow. This university prototype uses sample results when
              running in demo mode. Live research and model outputs depend on connected services.
            </p>
            <Pipeline />
          </section>
          <section id="advisors">
            <p className="eyebrow">Meet the agents</p>
            <h2>Four perspectives on one decision.</h2>
            <div className="advisor-grid">
              {advisors.map(({ icon: Icon, role, specialty, description, tone }) => (
                <AdvisorCard key={role} tone={tone}>
                  <span className="advisor-card-icon">
                    <Icon aria-hidden="true" size={23} />
                  </span>
                  <h3>{role}</h3>
                  <p className="advisor-specialty">{specialty}</p>
                  <p className="advisor-description">{description}</p>
                </AdvisorCard>
              ))}
            </div>
          </section>

          <section className="feature-split">
            <div>
              <BookOpenCheck aria-hidden="true" />
              <h2>Trace a claim to its source.</h2>
              <p>
                Market Intel connects findings to the approved documents and news supplied with each
                analysis. Check citations and publication dates, and spot gaps in the evidence.
              </p>
            </div>
            <div className="sample-chart">
              <ChartSpline aria-hidden="true" />
              <h3>Compare possible outcomes</h3>
              <p>Sample simulation · Paid orders in the first 90 days</p>
              <OutcomeChart cases={orders} unit="orders" />
            </div>
          </section>
          <section className="trust-section">
            <ShieldCheck aria-hidden="true" />
            <h2>Review the reasoning before you commit.</h2>
            <p>
              Inspect risk, confidence and the assumptions behind each outcome. Your saved scenarios
              and reports are tied to your account. You make the final decision.
            </p>
          </section>
          <section className="faq-section" id="faq" aria-labelledby="faq-title">
            <div className="landing-section-lead">
              <h2 id="faq-title">Frequently asked questions</h2>
            </div>
            <div className="faq-grid">
              {questions.map(({ question, answer }) => (
                <details key={question}>
                  <summary>
                    <CircleHelp aria-hidden="true" size={19} />
                    {question}
                    <span aria-hidden="true" className="faq-toggle" />
                  </summary>
                  <p>{answer}</p>
                </details>
              ))}
            </div>
          </section>
          <section className="landing-closing" aria-labelledby="closing-title">
            <h2 id="closing-title">Bring your next decision.</h2>
            <p>
              {authenticated
                ? "Return to your workspace to continue."
                : "Set up your workspace to get started."}
            </p>
            <Link href={primaryHref} className="landing-button">
              {primaryLabel}
            </Link>
          </section>
        </div>
      </main>
      <footer className="landing-footer landing-width">
        <Brand />
        <p>University decision-support prototype</p>
        <Link href={authenticated ? "/dashboard" : "/sign-in"}>
          {authenticated ? primaryLabel : "Sign in"}
        </Link>
      </footer>
    </div>
  );
}
