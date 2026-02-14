"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  LayoutGrid,
  Plus,
  Settings,
  LogOut,
  Terminal,
  ShieldCheck,
  ShieldAlert,
  Copy,
  Check,
  Loader2,
  ArrowLeft,
  ChevronRight,
  User,
  Users,
  Bell,
  Menu,
  X,
  Shield,
  Download,
  BookOpen,
  Zap,
  MoreHorizontal,
  ExternalLink,
  Key,
} from "lucide-react";

// shadcn/ui Components
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

// --- Types ---
type App = {
  id: string;
  name: string;
  publishable_key: string;
  oauth_mode: string;
  google_client_id?: string | null;
  google_redirect_uri?: string | null;
  google_client_secret_configured?: boolean;
  users_count?: number;
  created_at?: string | null;
};

type CreatedApp = {
  id: string;
  name: string;
  publishable_key: string;
  secret: string;
  verified_login_secret: string;
  oauth_mode: string;
};

// --- Navigation Item Component ---
interface NavItemProps {
  icon: React.ReactNode;
  label: string;
  active?: boolean;
  onClick?: () => void;
}

const NavItem = ({ icon, label, active, onClick }: NavItemProps) => (
  <button
    onClick={onClick}
    className={`flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition-colors ${
      active
        ? "bg-sidebar-accent text-sidebar-accent-foreground"
        : "text-sidebar-foreground hover:bg-sidebar-accent/50 hover:text-sidebar-accent-foreground"
    }`}
  >
    {icon}
    <span>{label}</span>
  </button>
);

// --- Stat Card Component ---
interface StatCardProps {
  icon: React.ReactNode;
  iconBgClass: string;
  value: string;
  label: string;
}

const StatCard = ({ icon, iconBgClass, value, label }: StatCardProps) => (
  <Card className="border">
    <CardContent className="flex flex-col gap-4 p-6">
      <div className={`flex h-10 w-10 items-center justify-center rounded-lg ${iconBgClass}`}>
        {icon}
      </div>
      <div>
        <div className="text-3xl font-semibold tracking-tight">{value}</div>
        <div className="text-sm text-muted-foreground">{label}</div>
      </div>
    </CardContent>
  </Card>
);

// --- Application Card Component ---
interface AppCardProps {
  app: App;
  onClick: () => void;
}

const AppCard = ({ app, onClick }: AppCardProps) => {
  const initials = app.name.substring(0, 2).toUpperCase();
  const colors = [
    "bg-blue-100 text-blue-600",
    "bg-green-100 text-green-600",
    "bg-amber-100 text-amber-600",
    "bg-purple-100 text-purple-600",
    "bg-pink-100 text-pink-600",
  ];
  const colorClass = colors[app.name.length % colors.length];

  return (
    <Card
      className="group cursor-pointer border transition-all duration-200 hover:border-primary/50 hover:shadow-md"
      onClick={onClick}
    >
      <CardContent className="p-6">
        <div className="mb-4 flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className={`flex h-12 w-12 items-center justify-center rounded-xl ${colorClass}`}>
              <span className="text-sm font-bold">{initials}</span>
            </div>
            <div>
              <h3 className="font-semibold text-foreground group-hover:text-primary transition-colors">
                {app.name}
              </h3>
              <p className="text-xs text-muted-foreground font-mono">{app.id}</p>
            </div>
          </div>
          <Badge variant={app.oauth_mode === "hosted" ? "default" : "secondary"}>
            {app.oauth_mode === "hosted" ? "Hosted" : "BYOK"}
          </Badge>
        </div>
        <Separator className="my-4" />
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Publishable Key</span>
          <code className="text-xs font-mono text-foreground">
            {app.publishable_key.slice(0, 16)}...
          </code>
        </div>
      </CardContent>
    </Card>
  );
};

// --- Code Block Component ---
const CodeBlock = ({ label, value, secret = false }: { label: string; value: string; secret?: boolean }) => {
  const [revealed, setRevealed] = useState(!secret);
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="rounded-lg border bg-muted/50">
      <div className="flex items-center justify-between border-b bg-card px-4 py-3">
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
        <div className="flex items-center gap-2">
          {secret && (
            <Button variant="ghost" size="sm" className="h-7 text-xs" onClick={() => setRevealed(!revealed)}>
              {revealed ? "Hide" : "Reveal"}
            </Button>
          )}
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={handleCopy}>
            {copied ? <Check size={14} className="text-green-500" /> : <Copy size={14} />}
          </Button>
        </div>
      </div>
      <div className="px-4 py-3">
        <code className="font-mono text-sm break-all">
          {revealed ? value : "•".repeat(Math.min(value.length, 32))}
        </code>
      </div>
    </div>
  );
};

// --- Sidebar Component ---
interface SidebarProps {
  selectedApp: App | null;
  onNavigateHome: () => void;
  onNavigateApp: (app: App) => void;
  apps: App[];
}

const Sidebar = ({ selectedApp, onNavigateHome, apps }: SidebarProps) => (
  <div className="flex h-full w-64 flex-col border-r bg-sidebar">
    {/* Logo */}
    <div className="flex h-16 items-center gap-3 border-b border-sidebar-border px-6">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
        <Terminal size={18} />
      </div>
      <span className="text-lg font-semibold text-sidebar-foreground">Logeral</span>
    </div>

    {/* Navigation */}
    <div className="flex-1 overflow-auto py-4 px-3">
      {!selectedApp ? (
        <>
          <div className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-sidebar-foreground/60">
            Platform
          </div>
          <div className="space-y-1">
            <NavItem icon={<LayoutGrid size={18} />} label="Applications" active />
            <NavItem icon={<Users size={18} />} label="Team Members" />
            <NavItem icon={<User size={18} />} label="Account" />
          </div>

          <div className="mb-2 mt-6 px-3 text-xs font-semibold uppercase tracking-wider text-sidebar-foreground/60">
            Settings
          </div>
          <div className="space-y-1">
            <NavItem icon={<Settings size={18} />} label="Configuration" />
            <NavItem icon={<Shield size={18} />} label="Security" />
          </div>
        </>
      ) : (
        <>
          <Button variant="ghost" size="sm" onClick={onNavigateHome} className="mb-4 w-full justify-start">
            <ArrowLeft size={16} className="mr-2" />
            Back to Apps
          </Button>

          <div className="mb-4 flex items-center gap-3 px-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground font-bold text-sm">
              {selectedApp.name.substring(0, 2).toUpperCase()}
            </div>
            <div className="overflow-hidden">
              <div className="truncate font-semibold text-sidebar-foreground">{selectedApp.name}</div>
              <div className="text-xs text-sidebar-foreground/60">Free Plan</div>
            </div>
          </div>

          <div className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-sidebar-foreground/60">
            Application
          </div>
          <div className="space-y-1">
            <NavItem icon={<LayoutGrid size={18} />} label="Overview" active />
            <NavItem icon={<Settings size={18} />} label="Configuration" />
          </div>
        </>
      )}
    </div>

    {/* User Profile */}
    <div className="border-t border-sidebar-border p-4">
      <div className="flex items-center gap-3">
        <Avatar className="h-9 w-9">
          <AvatarFallback className="bg-secondary text-secondary-foreground text-sm font-medium">
            JD
          </AvatarFallback>
        </Avatar>
        <div className="flex-1 overflow-hidden">
          <p className="text-sm font-medium text-sidebar-foreground truncate">John Doe</p>
          <p className="text-xs text-sidebar-foreground/60 truncate">john@example.com</p>
        </div>
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Link href="/">
                <Button variant="ghost" size="icon" className="h-8 w-8 text-sidebar-foreground/60">
                  <LogOut size={16} />
                </Button>
              </Link>
            </TooltipTrigger>
            <TooltipContent>
              <p>Sign out</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      </div>
    </div>
  </div>
);

// --- Main Dashboard ---
export default function DashboardPage() {
  const searchParams = useSearchParams();
  const [apps, setApps] = useState<App[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Navigation State
  const [view, setView] = useState<"list" | "create" | "created" | "app">("list");
  const [activeTab, setActiveTab] = useState("overview");
  const [selectedApp, setSelectedApp] = useState<App | null>(null);
  const [createdApp, setCreatedApp] = useState<CreatedApp | null>(null);

  // Forms State
  const [createName, setCreateName] = useState("");
  const [createLoading, setCreateLoading] = useState(false);

  const [settingsName, setSettingsName] = useState("");
  const [oauthMode, setOauthMode] = useState<"byok" | "hosted">("byok");
  const [googleClientId, setGoogleClientId] = useState("");
  const [googleClientSecret, setGoogleClientSecret] = useState("");
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [settingsSaved, setSettingsSaved] = useState(false);

  // Initial Load
  useEffect(() => {
    fetch("/api/applications")
      .then((r) => {
        if (!r.ok) throw new Error(r.status === 401 ? "Unauthorized" : "Failed to load");
        return r.json();
      })
      .then((data) => setApps(data.applications || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  // Handle URL params for direct linking
  useEffect(() => {
    if (loading) return;
    const appId = searchParams.get("app");
    if (appId && !selectedApp) {
      const app = apps.find((a) => a.id === appId);
      if (app) selectApp(app);
    }
  }, [loading, apps, searchParams, selectedApp]);

  // Sync Settings Form
  useEffect(() => {
    if (selectedApp) {
      setSettingsName(selectedApp.name || "");
      setOauthMode((selectedApp.oauth_mode || "byok") as "byok" | "hosted");
      setGoogleClientId(selectedApp.google_client_id || "");
      // google_redirect_uri is auto-generated per app (read-only)
    }
  }, [selectedApp]);

  // Actions
  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateLoading(true);
    try {
      const res = await fetch("/api/applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: createName || "My App" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      setCreatedApp(data);
      setApps((prev) => [...prev, { ...data, oauth_mode: data.oauth_mode || "byok" }]);
      setView("created");
    } catch (err) {
      alert(err instanceof Error ? err.message : "Failed");
    } finally {
      setCreateLoading(false);
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedApp) return;
    setSettingsLoading(true);
    try {
      const res = await fetch(`/api/applications/${encodeURIComponent(selectedApp.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: settingsName || undefined,
          oauth_mode: oauthMode,
          google_client_id: oauthMode === "hosted" ? googleClientId || undefined : undefined,
          google_client_secret: oauthMode === "hosted" && googleClientSecret ? googleClientSecret : undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      setSelectedApp(data);
      setApps((prev) => prev.map((a) => (a.id === data.id ? { ...a, ...data } : a)));
      setSettingsSaved(true);
      setTimeout(() => setSettingsSaved(false), 2000);
    } catch (err) {
      alert(err instanceof Error ? err.message : "Failed");
    } finally {
      setSettingsLoading(false);
    }
  };

  const selectApp = async (app: App) => {
    setSelectedApp(app);
    setView("app");
    setActiveTab("overview");
    setMobileMenuOpen(false);
    // Fetch full app details (OAuth config not in list response)
    try {
      const r = await fetch(`/api/applications/${encodeURIComponent(app.id)}`);
      if (r.ok) {
        const full = await r.json();
        setSelectedApp(full);
      }
    } catch {
      /* use list data as fallback */
    }
  };

  const goHome = () => {
    setView("list");
    setSelectedApp(null);
    setMobileMenuOpen(false);
  };

  if (loading)
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <Loader2 className="animate-spin text-muted-foreground" size={32} />
      </div>
    );
  if (error) return <div className="p-8 text-center text-destructive">{error}</div>;

  return (
    <div className="flex h-screen w-full bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex">
        <Sidebar
          selectedApp={selectedApp}
          onNavigateHome={goHome}
          onNavigateApp={selectApp}
          apps={apps}
        />
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileMenuOpen(false)} />
          <aside className="relative flex w-64 flex-col bg-sidebar">
            <div className="absolute right-2 top-2">
              <Button variant="ghost" size="icon" onClick={() => setMobileMenuOpen(false)}>
                <X size={18} />
              </Button>
            </div>
            <Sidebar
              selectedApp={selectedApp}
              onNavigateHome={goHome}
              onNavigateApp={selectApp}
              apps={apps}
            />
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Header */}
        <header className="flex h-16 items-center justify-between border-b bg-card px-4 md:px-6">
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="icon" className="md:hidden" onClick={() => setMobileMenuOpen(true)}>
              <Menu size={20} />
            </Button>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <span className="hover:text-foreground cursor-pointer" onClick={goHome}>
                Logeral
              </span>
              <ChevronRight size={14} />
              {selectedApp ? (
                <span className="font-medium text-foreground">{selectedApp.name}</span>
              ) : (
                <span className="font-medium text-foreground">Dashboard</span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="ghost" size="icon" className="text-muted-foreground">
                    <Bell size={18} />
                  </Button>
                </TooltipTrigger>
                <TooltipContent>
                  <p>Notifications</p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
            <Avatar className="h-8 w-8">
              <AvatarFallback className="bg-secondary text-secondary-foreground text-xs">JD</AvatarFallback>
            </Avatar>
          </div>
        </header>

        {/* Main Content Area */}
        <main className="flex-1 overflow-y-auto bg-background p-4 md:p-8">
          <div className="mx-auto max-w-6xl">
            {/* VIEW: List Apps */}
            {view === "list" && (
              <div className="space-y-8">
                {/* Page Header */}
                <div className="flex items-center justify-between">
                  <div>
                    <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
                    <p className="text-sm text-muted-foreground">
                      Manage your OAuth applications and API keys.
                    </p>
                  </div>
                  <Button onClick={() => setView("create")}>
                    <Plus size={16} className="mr-2" />
                    Create Application
                  </Button>
                </div>

                {/* Stats Row */}
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <StatCard
                    icon={<LayoutGrid size={20} className="text-blue-600" />}
                    iconBgClass="bg-blue-100"
                    value={apps.length.toString()}
                    label="Total Applications"
                  />
                  <StatCard
                    icon={<Users size={20} className="text-green-600" />}
                    iconBgClass="bg-green-100"
                    value="2,847"
                    label="Active Users"
                  />
                  <StatCard
                    icon={<Zap size={20} className="text-amber-600" />}
                    iconBgClass="bg-amber-100"
                    value="1.2M"
                    label="API Requests"
                  />
                </div>

                {/* Applications Section */}
                <div>
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-lg font-semibold">Your Applications</h2>
                    {apps.length > 0 && (
                      <Button variant="ghost" size="sm" className="text-primary">
                        View all <ChevronRight size={16} className="ml-1" />
                      </Button>
                    )}
                  </div>

                  {apps.length === 0 ? (
                    <Card className="border-dashed">
                      <CardContent className="flex flex-col items-center justify-center py-16 text-center">
                        <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-muted">
                          <LayoutGrid size={28} className="text-muted-foreground" />
                        </div>
                        <h3 className="text-lg font-medium">No applications yet</h3>
                        <p className="mb-6 mt-2 max-w-sm text-sm text-muted-foreground">
                          Get started by creating your first OAuth application.
                        </p>
                        <Button onClick={() => setView("create")}>
                          <Plus size={16} className="mr-2" />
                          Create Application
                        </Button>
                      </CardContent>
                    </Card>
                  ) : (
                    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                      {apps.map((app) => (
                        <AppCard key={app.id} app={app} onClick={() => selectApp(app)} />
                      ))}

                      {/* Add New Card */}
                      <Card
                        className="group cursor-pointer border-dashed transition-all duration-200 hover:border-primary/50 hover:bg-muted/50"
                        onClick={() => setView("create")}
                      >
                        <CardContent className="flex h-full flex-col items-center justify-center p-6 text-center">
                          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-muted transition-colors group-hover:bg-primary/10">
                            <Plus size={24} className="text-muted-foreground transition-colors group-hover:text-primary" />
                          </div>
                          <h3 className="font-medium text-foreground">Create New Application</h3>
                          <p className="mt-1 text-sm text-muted-foreground">Set up a new OAuth application</p>
                        </CardContent>
                      </Card>
                    </div>
                  )}
                </div>

                {/* Quick Actions */}
                <div className="flex flex-wrap gap-3">
                  <Button variant="secondary" className="gap-2">
                    <Download size={16} />
                    Export Data
                  </Button>
                  <Button variant="secondary" className="gap-2">
                    <BookOpen size={16} />
                    Documentation
                  </Button>
                  <Button variant="outline" className="gap-2">
                    <ExternalLink size={16} />
                    API Reference
                  </Button>
                </div>
              </div>
            )}

            {/* VIEW: Create App */}
            {view === "create" && (
              <div className="mx-auto max-w-lg">
                <Button variant="ghost" onClick={goHome} className="mb-6 -ml-2">
                  <ArrowLeft size={16} className="mr-2" />
                  Back to Dashboard
                </Button>
                <Card>
                  <CardHeader>
                    <CardTitle>Create New Application</CardTitle>
                    <CardDescription>
                      This will generate your API credentials. Keep your secret keys safe.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleCreate} className="space-y-4">
                      <div className="space-y-2">
                        <Label htmlFor="appName">Application Name</Label>
                        <Input
                          id="appName"
                          placeholder="e.g., My SaaS Platform"
                          value={createName}
                          onChange={(e) => setCreateName(e.target.value)}
                          autoFocus
                        />
                      </div>
                      <div className="flex justify-end gap-3 pt-2">
                        <Button type="button" variant="outline" onClick={goHome}>
                          Cancel
                        </Button>
                        <Button type="submit" disabled={createLoading}>
                          {createLoading && <Loader2 size={16} className="mr-2 animate-spin" />}
                          Create Application
                        </Button>
                      </div>
                    </form>
                  </CardContent>
                </Card>
              </div>
            )}

            {/* VIEW: Created Success */}
            {view === "created" && createdApp && (
              <div className="mx-auto max-w-2xl space-y-6">
                <div className="rounded-lg border border-green-200 bg-green-50 p-4 dark:border-green-900/30 dark:bg-green-900/20">
                  <div className="flex items-center gap-2 font-semibold text-green-900 dark:text-green-200">
                    <Check size={20} />
                    Application Created Successfully
                  </div>
                  <p className="mt-1 text-sm text-green-800 dark:text-green-300">
                    Please copy your secret keys now. They will not be shown again.
                  </p>
                </div>

                <Card>
                  <CardHeader>
                    <CardTitle>API Credentials</CardTitle>
                    <CardDescription>Store these credentials securely.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <CodeBlock label="Publishable Key (Public)" value={createdApp.publishable_key} />
                    <CodeBlock label="Secret Key (Server-side only)" value={createdApp.secret} secret />
                    <CodeBlock label="Verified Login Secret (BYOK Env)" value={createdApp.verified_login_secret} secret />
                  </CardContent>
                </Card>

                <div className="flex justify-end">
                  <Button
                    onClick={() =>
                      selectApp({
                        ...createdApp,
                        oauth_mode: createdApp.oauth_mode || "byok",
                      } as App)
                    }
                  >
                    Go to Application <ChevronRight size={16} className="ml-2" />
                  </Button>
                </div>
              </div>
            )}

            {/* VIEW: App Details */}
            {view === "app" && selectedApp && (
              <div className="space-y-6">
                {/* App Header */}
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-4">
                    <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-primary text-primary-foreground text-xl font-bold">
                      {selectedApp.name.substring(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <h1 className="text-2xl font-bold">{selectedApp.name}</h1>
                      <div className="mt-1 flex items-center gap-2 text-sm text-muted-foreground">
                        <span className="font-mono">{selectedApp.id}</span>
                        <Badge variant={selectedApp.oauth_mode === "hosted" ? "default" : "secondary"}>
                          {selectedApp.oauth_mode === "hosted" ? "Hosted" : "BYOK"}
                        </Badge>
                      </div>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" className="gap-2">
                      <ExternalLink size={14} />
                      View Docs
                    </Button>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="ghost" size="icon">
                          <MoreHorizontal size={18} />
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuLabel>Actions</DropdownMenuLabel>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem className="text-destructive">
                          <ShieldAlert size={14} className="mr-2" />
                          Roll Keys
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </div>
                </div>

                {/* Tabs */}
                <div className="border-b">
                  <div className="flex gap-6">
                    <button
                      onClick={() => setActiveTab("overview")}
                      className={`border-b-2 px-1 pb-3 text-sm font-medium transition-colors ${
                        activeTab === "overview"
                          ? "border-primary text-foreground"
                          : "border-transparent text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      Overview
                    </button>
                    <button
                      onClick={() => setActiveTab("settings")}
                      className={`border-b-2 px-1 pb-3 text-sm font-medium transition-colors ${
                        activeTab === "settings"
                          ? "border-primary text-foreground"
                          : "border-transparent text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      Configuration
                    </button>
                  </div>
                </div>

                {/* Tab: Overview */}
                {activeTab === "overview" && (
                  <div className="grid gap-6 lg:grid-cols-3">
                    <div className="lg:col-span-2 space-y-6">
                      <Card>
                        <CardHeader>
                          <CardTitle>API Keys</CardTitle>
                          <CardDescription>
                            Use these keys to authenticate your API requests.
                          </CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                          <CodeBlock label="Publishable Key" value={selectedApp.publishable_key} />
                          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-900/30 dark:bg-amber-900/20 dark:text-amber-200">
                            <div className="flex items-start gap-3">
                              <ShieldAlert size={18} className="mt-0.5 shrink-0" />
                              <div>
                                <p className="font-medium">Secret keys are hidden for security</p>
                                <p className="mt-1 text-amber-800/80 dark:text-amber-300/80">
                                  If you lost your secret keys, you can roll them using the actions menu.
                                  This will invalidate the old keys.
                                </p>
                              </div>
                            </div>
                          </div>
                        </CardContent>
                      </Card>

                      <Card>
                        <CardHeader>
                          <CardTitle>Quick Start</CardTitle>
                          <CardDescription>Integrate OAuth in your application.</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                          <div className="rounded-lg border bg-muted/50 p-4">
                            <p className="mb-2 text-sm font-medium">Installation</p>
                            <code className="block rounded bg-muted p-3 text-sm font-mono">
                              npm install @logeral/auth
                            </code>
                          </div>
                          <div className="rounded-lg border bg-muted/50 p-4">
                            <p className="mb-2 text-sm font-medium">Usage</p>
                            <code className="block rounded bg-muted p-3 text-xs font-mono whitespace-pre">
                              {`import { LogeralAuth } from '@logeral/auth';

const auth = new LogeralAuth({
  publishableKey: '${selectedApp.publishable_key.slice(0, 20)}...'
});`}
                            </code>
                          </div>
                        </CardContent>
                      </Card>
                    </div>

                    <div className="space-y-6">
                      <Card>
                        <CardHeader>
                          <CardTitle>Application Stats</CardTitle>
                        </CardHeader>
                        <CardContent>
                          <dl className="space-y-4">
                            <div className="flex items-center justify-between">
                              <dt className="text-sm text-muted-foreground">Total Users</dt>
                              <dd className="text-2xl font-semibold">{selectedApp.users_count ?? 0}</dd>
                            </div>
                            <Separator />
                            <div className="flex items-center justify-between">
                              <dt className="text-sm text-muted-foreground">Active Sessions</dt>
                              <dd className="text-2xl font-semibold">0</dd>
                            </div>
                            <Separator />
                            <div className="flex items-center justify-between">
                              <dt className="text-sm text-muted-foreground">OAuth Mode</dt>
                              <dd>
                                <Badge variant="secondary">
                                  {selectedApp.oauth_mode === "hosted" ? "Hosted" : "BYOK"}
                                </Badge>
                              </dd>
                            </div>
                          </dl>
                        </CardContent>
                      </Card>
                    </div>
                  </div>
                )}

                {/* Tab: Settings */}
                {activeTab === "settings" && (
                  <div className="mx-auto max-w-3xl space-y-6">
                    <Card>
                      <CardHeader>
                        <CardTitle>General Settings</CardTitle>
                        <CardDescription>Update your application name and basic configuration.</CardDescription>
                      </CardHeader>
                      <CardContent>
                        <form onSubmit={handleSaveSettings} className="space-y-4">
                          <div className="space-y-2">
                            <Label htmlFor="appName">Application Name</Label>
                            <Input
                              id="appName"
                              value={settingsName}
                              onChange={(e) => setSettingsName(e.target.value)}
                            />
                          </div>
                          <div className="flex justify-end">
                            <Button type="submit" disabled={settingsLoading}>
                              {settingsLoading ? (
                                <Loader2 size={16} className="mr-2 animate-spin" />
                              ) : settingsSaved ? (
                                <Check size={16} className="mr-2" />
                              ) : null}
                              {settingsSaved ? "Saved!" : "Save Changes"}
                            </Button>
                          </div>
                        </form>
                      </CardContent>
                    </Card>

                    <Card>
                      <CardHeader>
                        <CardTitle>OAuth Configuration</CardTitle>
                        <CardDescription>Configure how users authenticate with your application.</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-6">
                        <div className="space-y-4">
                          <label className="flex cursor-pointer items-start gap-4 rounded-lg border p-4 transition-colors hover:bg-muted/50 has-[:checked]:border-primary">
                            <input
                              type="radio"
                              name="oauth_mode"
                              checked={oauthMode === "byok"}
                              onChange={() => setOauthMode("byok")}
                              className="mt-1"
                            />
                            <div>
                              <p className="font-medium">BYOK (Bring Your Own Keys)</p>
                              <p className="text-sm text-muted-foreground">
                                Your frontend handles Google Auth directly. Logeral verifies the token.
                              </p>
                            </div>
                          </label>

                          <label className="flex cursor-pointer items-start gap-4 rounded-lg border p-4 transition-colors hover:bg-muted/50 has-[:checked]:border-primary">
                            <input
                              type="radio"
                              name="oauth_mode"
                              checked={oauthMode === "hosted"}
                              onChange={() => setOauthMode("hosted")}
                              className="mt-1"
                            />
                            <div>
                              <p className="font-medium">Hosted OAuth</p>
                              <p className="text-sm text-muted-foreground">
                                Logeral handles the OAuth flow. You provide Google credentials below.
                              </p>
                            </div>
                          </label>
                        </div>

                        {oauthMode === "hosted" && (
                          <div className="space-y-4 border-l-2 border-muted pl-6">
                            <div className="space-y-2">
                              <Label htmlFor="clientId">Google Client ID</Label>
                              <Input
                                id="clientId"
                                value={googleClientId}
                                onChange={(e) => setGoogleClientId(e.target.value)}
                                placeholder="xxx.apps.googleusercontent.com"
                                className="font-mono"
                              />
                            </div>
                            <div className="space-y-2">
                              <Label htmlFor="clientSecret">Google Client Secret</Label>
                              <Input
                                id="clientSecret"
                                type="password"
                                value={googleClientSecret}
                                onChange={(e) => setGoogleClientSecret(e.target.value)}
                                placeholder={
                                  selectedApp.google_client_secret_configured
                                    ? "•••••••• (configured)"
                                    : "Enter to set"
                                }
                                className="font-mono"
                              />
                              {selectedApp.google_client_secret_configured && !googleClientSecret && (
                                <p className="text-xs text-muted-foreground">
                                  Secret is stored. Leave empty to keep, or enter a new one to replace.
                                </p>
                              )}
                            </div>
                            <div className="space-y-2">
                              <Label>Authorized redirect URI (set this in Google Cloud Console)</Label>
                              <div className="flex gap-2">
                                <Input
                                  readOnly
                                  value={selectedApp.google_redirect_uri || ""}
                                  className="font-mono bg-muted"
                                />
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => {
                                    navigator.clipboard.writeText(selectedApp.google_redirect_uri || "");
                                  }}
                                >
                                  <Copy size={14} className="mr-1" />
                                  Copy
                                </Button>
                              </div>
                              <p className="text-xs text-muted-foreground">
                                In Google Cloud Console → Credentials → your OAuth client → Authorized redirect URIs, add this exact URL.
                              </p>
                            </div>
                          </div>
                        )}

                        <div className="flex justify-end pt-4">
                          <Button onClick={handleSaveSettings} disabled={settingsLoading}>
                            {settingsLoading ? (
                              <Loader2 size={16} className="mr-2 animate-spin" />
                            ) : (
                              <Check size={16} className="mr-2" />
                            )}
                            Save Configuration
                          </Button>
                        </div>
                      </CardContent>
                    </Card>
                  </div>
                )}
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
