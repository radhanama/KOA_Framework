import { AnswersPage } from "../pages/AnswersPage";
import { CompetencyQuestionsPage } from "../pages/CompetencyQuestionsPage";
import { HomePage } from "../pages/HomePage";
import { KnowledgeBasePage } from "../pages/KnowledgeBasePage";
import { OnboardingPage } from "../pages/OnboardingPage";
import { RequirementsPage } from "../pages/RequirementsPage";
import { SemanticBridgePage } from "../pages/SemanticBridgePage";
import { SourcesPage } from "../pages/SourcesPage";

export const routes = [
  {
    path: "/",
    element: HomePage,
  },
  {
    path: "/sources",
    element: SourcesPage,
  },
  {
    path: "/onboarding",
    element: OnboardingPage,
  },
  {
    path: "/requirements",
    element: RequirementsPage,
  },
  {
    path: "/semantic-bridge",
    element: SemanticBridgePage,
  },
  {
    path: "/knowledge-base",
    element: KnowledgeBasePage,
  },
  {
    path: "/competency-questions",
    element: CompetencyQuestionsPage,
  },
  {
    path: "/answers",
    element: AnswersPage,
  },
];
