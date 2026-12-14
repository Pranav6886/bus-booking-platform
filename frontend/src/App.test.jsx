import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import api from "./services/api";

vi.mock("./services/api", () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn() },
}));

describe("GoBus public and account entry", () => {
  beforeEach(() => {
    localStorage.clear();
    api.get.mockReset();
    api.post.mockReset();
    api.get.mockResolvedValue({ data: [] });
  });

  afterEach(() => cleanup());

  it("submits city, date, and passenger count to trip search", async () => {
    render(<App />);
    fireEvent.change(screen.getByPlaceholderText("Enter source city"), { target: { value: "Mumbai" } });
    fireEvent.change(screen.getByPlaceholderText("Enter destination city"), { target: { value: "Pune" } });
    fireEvent.change(screen.getByLabelText(/journey date/i), { target: { value: "2027-01-20" } });
    fireEvent.change(screen.getByLabelText(/passengers/i), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: /search buses/i }));

    await waitFor(() => expect(api.get).toHaveBeenCalledWith("/trips/search", {
      params: { source_city: "Mumbai", destination_city: "Pune", travel_date: "2027-01-20", passenger_count: 2 },
    }));
    expect(await screen.findByText("No buses found for this journey.")).toBeTruthy();
  });

  it("signs in an operator through the operator login API", async () => {
    api.post.mockResolvedValue({ data: { access_token: "operator-token" } });
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /login \/ register/i }));
    fireEvent.click(screen.getByRole("button", { name: "Operator" }));
    fireEvent.change(screen.getByPlaceholderText("Email address"), { target: { value: "owner@example.com" } });
    fireEvent.change(screen.getByPlaceholderText("Password"), { target: { value: "a-strong-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Login" }));

    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/auth/operator/login", {
      email: "owner@example.com", password: "a-strong-password",
    }));
    await waitFor(() => expect(localStorage.getItem("account_type")).toBe("OPERATOR"));
  });
});
