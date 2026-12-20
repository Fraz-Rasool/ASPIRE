import Link from "next/link";
import {
  ChartNoAxesCombined,
  Compass,
  Boxes,
  Megaphone,
  SearchCheck,
  GitCompareArrows,
  ClipboardList,
  ShieldCheck,
  CircleHelp,
  Check,
  Layers3,
} from "lucide-react";
import { Brand } from "@/presentation/components/shared/brand";
import { ThemeSwitcher } from "@/presentation/components/ui/theme-switcher";
import { SoftReveal } from "@/presentation/components/shared/soft-reveal";
import { AdvisorCard } from "./advisor-card";
import { DecisionPreview } from "./decision-preview";

const steps = [
  {
    icon: ClipboardList,
    title: "Frame the decision",
    body: "Describe the business choice, alternatives and constraints so the analysis starts with your context.",
  },
  {
    icon: SearchCheck,
    title: "Compare evidence",
    body: "ASPIRE brings together relevant sources and four perspectives to surface trade-offs and gaps.",
  },
  {
    icon: GitCompareArrows,
    title: "Review the recommendation",
    body: "Inspect the reasoning, confidence and open questions before choosing what to do next.",
  },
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
      <header className="landing-header landing-width">
        <Brand />
        <nav className="landing-nav" aria-label="Main navigation">
          <Link href="#how-it-works">How it works</Link>
          <Link href="#advisors">Advisors</Link>
          <Link href="#example">Example</Link>
          <Link href="#faq">FAQ</Link>
        </nav>
        <div className="landing-header-actions">
          <ThemeSwitcher />
          {!authenticated && (
            <Link href="/sign-in" className="landing-header-signin">
              Sign in
            </Link>
          )}
          <Link href={primaryHref} className="landing-button landing-button-brand">
            {authenticated ? primaryLabel : "Create account"}
          </Link>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="landing-width">
        {message && (
          <p
            role="status"
            className="mb-3 rounded-lg border border-border bg-surface px-4 py-2 text-sm"
          >
            {message}
          </p>
        )}
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="hero-content">
            <p className="hero-context">
              <Layers3 aria-hidden="true" size={17} /> Business decision intelligence
            </p>
            <h1 id="landing-title">
              Make the call.
              <br />
              <em>
                <SoftReveal text="See the evidence." />
              </em>
            </h1>
            <p className="hero-description">
              Turn a business question into a decision you can explain. ASPIRE brings together
              evidence, four specialist advisors and a recommendation you can examine.
            </p>
            <div className="hero-actions">
              <Link href={primaryHref} className="landing-button landing-button-light">
                {primaryLabel}
              </Link>
              <Link href="#example" className="landing-button landing-button-outline">
                Explore an example
              </Link>
            </div>
          </div>
          <div className="hero-specimen">
            <span className="hero-specimen-icon">
              <SearchCheck aria-hidden="true" size={19} />
            </span>
            <span>
              <strong>Evidence before action</strong>
              <small>Compare assumptions and trade-offs</small>
            </span>
          </div>
        </section>

        <section className="workflow-section" id="how-it-works" aria-labelledby="workflow-title">
          <div className="landing-section-lead">
            <h2 id="workflow-title">From a question to a clear next step.</h2>
            <p>
              Start with what you know. See how each conclusion follows from the evidence you have.
            </p>
          </div>
          <ol className="workflow-list">
            {steps.map(({ icon: Icon, title, body }) => (
              <li key={title}>
                <Icon aria-hidden="true" size={24} />
                <h3>{title}</h3>
                <p>{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="advisor-section" id="advisors" aria-labelledby="advisors-title">
          <div className="landing-section-lead">
            <h2 id="advisors-title">Four perspectives on the same decision.</h2>
            <p>
              Different lenses help expose costs, implementation risks and opportunities a single
              assessment can miss.
            </p>
          </div>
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

        <section className="scenario-section" id="example" aria-labelledby="example-title">
          <div className="scenario-intro">
            <p className="scenario-label">Illustrative scenario</p>
            <h2 id="example-title">Should a café open a second location?</h2>
            <p>
              See how a recommendation changes when you look at the evidence, assumptions and
              confidence together.
            </p>
            <ul>
              <li>
                <Check size={17} aria-hidden="true" />
                Trace the recommendation to the inputs.
              </li>
              <li>
                <Check size={17} aria-hidden="true" />
                See what would change the answer.
              </li>
            </ul>
          </div>
          <DecisionPreview />
        </section>

        <section className="trust-section" aria-labelledby="trust-title">
          <ShieldCheck size={32} aria-hidden="true" />
          <div>
            <h2 id="trust-title">Review the reasoning before you commit.</h2>
            <p>
              Read the sources, check the assumptions and look for what is still unknown. ASPIRE
              supports your judgment on options and trade-offs.
            </p>
          </div>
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
          <Link href={primaryHref} className="landing-button landing-button-brand">
            {primaryLabel}
          </Link>
        </section>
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
