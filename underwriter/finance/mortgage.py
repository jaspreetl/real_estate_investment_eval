"""Mortgage calculation utilities."""

from __future__ import annotations


def monthly_payment(principal: float, annual_rate: float, term_years: int) -> float:
    """Calculate monthly P&I payment."""
    if principal <= 0:
        return 0.0
    if annual_rate <= 0:
        return principal / (term_years * 12)
    r = annual_rate / 12
    n = term_years * 12
    return principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)


def principal_paydown_over_years(
    principal: float, annual_rate: float, term_years: int, years: int
) -> float:
    """Calculate total principal paid down over N years."""
    if principal <= 0:
        return 0.0
    r = annual_rate / 12
    n = term_years * 12
    payment = monthly_payment(principal, annual_rate, term_years)
    balance = principal
    months = min(years * 12, n)
    for _ in range(months):
        interest = balance * r
        principal_paid = payment - interest
        balance -= principal_paid
    return principal - max(balance, 0)


def remaining_balance(
    principal: float, annual_rate: float, term_years: int, years_elapsed: int
) -> float:
    """Calculate remaining loan balance after N years."""
    if principal <= 0:
        return 0.0
    r = annual_rate / 12
    n = term_years * 12
    payment = monthly_payment(principal, annual_rate, term_years)
    balance = principal
    months = min(years_elapsed * 12, n)
    for _ in range(months):
        interest = balance * r
        principal_paid = payment - interest
        balance -= principal_paid
    return max(balance, 0)
