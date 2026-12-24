import { createRouter, createWebHistory } from "vue-router";
import MainLayout from "@/layouts/MainLayout.vue";
import EnvironmentView from "@/views/EnvironmentView.vue";
import ServiceView from "@/views/ServiceView.vue";
import StackView from "@/views/StackView.vue";
import StackTenantView from "@/views/StackTenantView.vue";
import AnsibleHostView from "@/views/AnsibleHostView.vue";
import AnsibleInventoryView from "@/views/AnsibleInventoryView.vue";
import FindingsView from "@/views/FindingsView.vue";
import OperationsView from "@/views/OperationsView.vue";
import OperationView from "@/views/OperationView.vue";
import AuditView from "@/views/AuditView.vue";
import StatsView from "@/views/StatsView.vue";
import CatalogView from "@/views/CatalogView.vue";
import TaskRunnerView from "@/views/TaskRunnerView.vue";
import OperatorTaskView from "@/views/OperatorTaskView.vue";
import NotFoundView from "@/views/NotFoundView.vue";
import { experimentEnabled } from "@/utils/runtimeConfig";
import { LABELS, pageTitle } from "@/utils/labels";
import { homeRedirectQuery, statsRedirect } from "@/utils/legacyRoutes";

const cnpgRoutes = experimentEnabled("cnpg-topology")
  ? [{
      path: "demo/cnpg",
      name: "cnpg-topology",
      component: () => import("@/views/CnpgTopologyView.vue"),
      meta: { title: pageTitle("Release Board deployment") },
    }]
  : [];

const taskRunnerRoutes = experimentEnabled("task-runner")
  ? [
      {
        path: "tasks",
        name: "task-runner",
        component: TaskRunnerView,
        meta: { title: pageTitle(LABELS.taskRunner) },
      },
      {
        path: "tasks/:taskId",
        name: "operator-task",
        component: OperatorTaskView,
        meta: { title: pageTitle("Operator task") },
      },
    ]
  : [];

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: "/",
      component: MainLayout,
      children: [
        {
          path: "",
          redirect: (to) => ({ name: "operations", query: homeRedirectQuery(to.query) }),
        },
        {
          path: "env/:envName",
          name: "environment",
          component: EnvironmentView,
          meta: { title: pageTitle(LABELS.environment) },
        },
        {
          path: "env/:envName/services/:serviceName",
          name: "service-in-env",
          component: ServiceView,
          meta: { title: pageTitle("Service") },
        },
        {
          path: "services/:serviceName",
          name: "service",
          component: ServiceView,
          meta: { title: pageTitle("Service") },
        },
        {
          path: "tenant/:tenant/stacks",
          name: "tenant-stacks",
          component: StackTenantView,
          meta: { title: pageTitle("Terraform tenant") },
        },
        {
          path: "tenant/:tenant/stacks/:stackId",
          name: "stack",
          component: StackView,
          meta: { title: pageTitle("Stack") },
        },
        {
          path: "ansible/:inventory",
          name: "ansible-inventory",
          component: AnsibleInventoryView,
          meta: { title: pageTitle("Inventory") },
        },
        {
          path: "ansible/:inventory/hosts/:host",
          name: "ansible-host",
          component: AnsibleHostView,
          meta: { title: pageTitle("Host") },
        },
        {
          path: "findings",
          name: "findings",
          component: FindingsView,
          meta: { title: pageTitle(LABELS.findings) },
        },
        {
          path: "problems",
          redirect: (to) => ({ name: "findings", query: to.query, hash: to.hash }),
        },
        {
          path: "operations",
          name: "operations",
          component: OperationsView,
          meta: { title: pageTitle(`${LABELS.operations} — ${LABELS.journal}`) },
        },
        {
          path: "operations/:operationId",
          name: "operation",
          component: OperationView,
          meta: { title: pageTitle("Operation") },
        },
        {
          path: "journal",
          redirect: (to) => ({ name: "operations", query: to.query, hash: to.hash }),
        },
        {
          path: "changes",
          redirect: (to) => ({ name: "operations", query: to.query, hash: to.hash }),
        },
        {
          path: "runs",
          name: "audit",
          component: AuditView,
          meta: { title: pageTitle(`${LABELS.runs} — ${LABELS.journal}`) },
        },
        {
          path: "audit",
          redirect: (to) => ({ name: "audit", query: to.query, hash: to.hash }),
        },
        {
          path: "catalog",
          name: "catalog",
          component: CatalogView,
          meta: { title: pageTitle(LABELS.catalog) },
        },
        ...cnpgRoutes,
        ...taskRunnerRoutes,
        {
          path: "stats",
          name: "stats",
          component: StatsView,
          beforeEnter: (to) => statsRedirect(to.query) || true,
          meta: { title: pageTitle(LABELS.statistics) },
        },
        {
          path: "stats-b",
          redirect: { name: "stats" },
        },
        {
          path: ":pathMatch(.*)*",
          name: "not-found",
          component: NotFoundView,
          meta: { title: pageTitle("Not found") },
        },
      ],
    },
  ],
});

router.beforeEach((to, _from, next) => {
  document.title = to.meta.title || "Arranger View";
  next();
});

export default router;
