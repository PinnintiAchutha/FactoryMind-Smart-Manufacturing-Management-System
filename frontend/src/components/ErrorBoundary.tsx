import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = {
    hasError: false,
    message: "",
  };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "Unexpected rendering failure",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("FactoryMind UI ErrorBoundary caught error:", error, info);
  }

  handleReset = () => {
    this.setState({ hasError: false, message: "" });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-[320px] flex items-center justify-center p-6">
          <div className="max-w-md w-full rounded-xl border border-rose-500/30 bg-white dark:bg-slate-900 p-6 shadow-sm text-center space-y-4">
            <div className="mx-auto w-11 h-11 rounded-full bg-rose-500/10 text-rose-500 flex items-center justify-center">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div className="space-y-1">
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Workspace View Interrupted
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-400 break-words">
                {this.state.message}
              </p>
            </div>
            <button
              type="button"
              onClick={this.handleReset}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-500 transition-colors"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Retry Workspace Render
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
