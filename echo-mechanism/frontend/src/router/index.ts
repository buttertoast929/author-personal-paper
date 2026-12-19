import {
  createRouter,
  createWebHistory,
  type RouteRecordRaw,
  type Router,
} from "vue-router";

import { useAuthStore } from "@/stores/auth";
import HomeView from "@/views/HomeView.vue";

declare module "vue-router" {
  interface RouteMeta {
    title?: string;
    phase?: string;
    lead?: string;
    planned?: string[];
    requiresAuth?: boolean;
    adminOnly?: boolean;
    guestOnly?: boolean;
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: "/",
    name: "home",
    component: HomeView,
    meta: { title: "回声机制" },
  },
  {
    path: "/login",
    name: "login",
    component: () => import("@/views/AuthView.vue"),
    meta: { title: "登录", guestOnly: true },
  },
  {
    path: "/register",
    name: "register",
    component: () => import("@/views/AuthView.vue"),
    meta: { title: "注册", guestOnly: true },
  },
  {
    path: "/origins",
    name: "origins",
    component: () => import("@/views/OriginListView.vue"),
    meta: { title: "公开原声" },
  },
  {
    path: "/echo-pool",
    name: "echo-pool",
    component: () => import("@/views/EchoPoolView.vue"),
    meta: { title: "回声池" },
  },
  {
    path: "/discovery-rules",
    name: "discovery-rules",
    component: () => import("@/views/DiscoveryRulesView.vue"),
    meta: { title: "回声池推荐规则" },
  },
  {
    path: "/origins/new",
    name: "new-origin",
    component: () => import("@/views/OriginEditorView.vue"),
    meta: { title: "留下我的原声", requiresAuth: true },
  },
  {
    path: "/origins/:id",
    name: "origin-detail",
    component: () => import("@/views/OriginDetailView.vue"),
    meta: { title: "原声详情" },
  },
  {
    path: "/origins/:id/edit",
    name: "edit-origin",
    component: () => import("@/views/OriginEditorView.vue"),
    meta: { title: "编辑原声", requiresAuth: true },
  },
  {
    path: "/me/origins",
    name: "my-origins",
    component: () => import("@/views/MyOriginsView.vue"),
    meta: { title: "我的原声", requiresAuth: true },
  },
  {
    path: "/me/echoes",
    name: "my-echoes",
    component: () => import("@/views/MyEchoesView.vue"),
    meta: { title: "我的回声", requiresAuth: true },
  },
  {
    path: "/capsules",
    name: "capsules",
    component: () => import("@/views/CapsulesView.vue"),
    meta: { title: "我的时间胶囊", requiresAuth: true },
  },
  {
    path: "/authorizations",
    name: "authorizations",
    component: () => import("@/views/AuthorizationsView.vue"),
    meta: { title: "授权管理", requiresAuth: true },
  },
  {
    path: "/invitations",
    name: "invitations",
    component: () => import("@/views/InvitationManageView.vue"),
    meta: { title: "我的邀请", requiresAuth: true },
  },
  {
    path: "/invitations/accept",
    name: "invitation-accept",
    component: () => import("@/views/InvitationAcceptView.vue"),
    meta: { title: "接受成员邀请" },
  },
  {
    path: "/settings",
    name: "settings",
    component: () => import("@/views/SettingsView.vue"),
    meta: { title: "个人设置", requiresAuth: true },
  },
  {
    path: "/admin",
    name: "admin",
    component: () => import("@/views/AdminView.vue"),
    meta: { title: "审核后台", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive",
    name: "archive-import",
    component: () => import("@/views/ArchiveImportView.vue"),
    meta: { title: "档案批量导入", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/library",
    name: "archive-library",
    component: () => import("@/views/ArchiveLibraryView.vue"),
    meta: { title: "档案工作台", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/collections/:id",
    name: "archive-collection-detail",
    component: () => import("@/views/ArchiveCollectionDetailView.vue"),
    meta: { title: "漂流本详情", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/pages/:id/browse",
    name: "archive-page-browser",
    component: () => import("@/views/ArchivePageBrowserView.vue"),
    meta: { title: "档案页面浏览器", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/entries",
    name: "archive-entry-list",
    component: () => import("@/views/ArchiveEntryListView.vue"),
    meta: { title: "内容条目管理", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/entries/new",
    name: "archive-entry-new",
    component: () => import("@/views/ArchiveEntryEditorView.vue"),
    meta: { title: "新建内容条目", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/entries/:id/edit",
    name: "archive-entry-edit",
    component: () => import("@/views/ArchiveEntryEditorView.vue"),
    meta: { title: "编辑内容条目", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/reviews",
    name: "archive-review-view",
    component: () => import("@/views/ArchiveReviewView.vue"),
    meta: { title: "档案审核", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/entries/:id/origin",
    name: "archive-entry-origin",
    component: () => import("@/views/ArchiveOriginPreviewView.vue"),
    meta: { title: "原声生成预览", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/authorizations",
    name: "archive-authorization-view",
    component: () => import("@/views/ArchiveAuthorizationView.vue"),
    meta: { title: "档案授权登记", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/pages/:id",
    name: "archive-page-detail",
    component: () => import("@/views/ArchivePageDetailView.vue"),
    meta: { title: "私有档案页", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/pages/:id/proofreading/history",
    name: "archive-proofread-history",
    component: () => import("@/views/ArchiveProofreadView.vue"),
    meta: { title: "校对版本历史", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/admin/archive/pages/:id/proofreading",
    name: "archive-proofread",
    component: () => import("@/views/ArchiveProofreadView.vue"),
    meta: { title: "OCR 人工校对", requiresAuth: true, adminOnly: true },
  },
  {
    path: "/roadmap",
    alias: "/about",
    name: "roadmap",
    component: () => import("@/views/RoadmapView.vue"),
    meta: { title: "关于回声" },
  },
  {
    path: "/:pathMatch(.*)*",
    name: "not-found",
    component: () => import("@/views/NotFoundView.vue"),
    meta: { title: "没有找到这一页" },
  },
];

export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});

export function installAuthGuard(target: Router): void {
  target.beforeEach(async (to) => {
    const auth = useAuthStore();
    if (!auth.initialized) await auth.restore();
    if (to.meta.requiresAuth && !auth.isAuthenticated) {
      return { name: "login", query: { redirect: to.fullPath } };
    }
    if (to.meta.adminOnly && !auth.isAdmin) return { name: "home" };
    if (to.meta.guestOnly && auth.isAuthenticated) return { name: "origins" };
    return true;
  });
}

installAuthGuard(router);

router.afterEach((to) => {
  document.title =
    to.name === "home"
      ? "回声机制 · 有些声音，需要很久才能抵达"
      : `${to.meta.title ?? "回声机制"} · 回声机制`;
});
