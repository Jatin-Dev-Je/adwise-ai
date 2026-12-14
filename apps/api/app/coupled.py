"""Integer minor-unit allocation with optional whole bookings."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal as D, ROUND_DOWN
from math import inf

from .contracts import PortfolioRules

MAX_CAMPAIGNS=85


def solve(eligible,goals,scenario,usable,quantum):
    portfolio=scenario.portfolio or PortfolioRules()
    if not eligible:
        return {},[],None
    if len(eligible)>MAX_CAMPAIGNS:
        return {},[],"The joint plan exceeds the local solver campaign limit. Narrow the reporting segment."
    import numpy as np
    from scipy.optimize import Bounds,LinearConstraint,milp

    candidates={item[4]["key"]:item for item in eligible}
    conditional=portfolio.minimum_spend
    booking_members={key for pkg in portfolio.packages for key in pkg.legs}
    variables=[]
    useful_packages=[]
    def minor(amount):
        return int((amount/quantum).to_integral_value(rounding=ROUND_DOWN))
    for key in candidates:
        if key not in booking_members:
            minimum=minor(conditional.get(key,D(0)))
            upper=minor(candidates[key][1])
            if minimum<=upper and upper>0:
                variables.append(({key:1},minimum,upper,3 if minimum else 1,None))
    for package in portfolio.packages:
        if not all(key in candidates and value%quantum==0 for key,value in package.legs.items()):
            continue
        if any(value>candidates[key][1] for key,value in package.legs.items()):
            continue
        useful_packages.append(package.key)
        variables.append(({key:minor(value) for key,value in package.legs.items()},0,1,1,package))
    if not variables:
        return {},[],"No eligible allocation satisfies the declared campaign limits or package terms."
    matrix=[]
    lower=[]
    upper=[]
    def row(values,lo=-inf,hi=inf):
        matrix.append(values)
        lower.append(lo)
        upper.append(hi)
    def linear(weights):
        return [sum(weights.get(key,0)*count for key,count in legs.items()) for legs,*_ in variables]
    row(linear(dict.fromkeys(candidates,1)),hi=minor(usable))
    for key,candidate in candidates.items():
        row(linear({key:1}),hi=minor(candidate[1]))
        if key in booking_members and conditional.get(key,0)>0:
            # For any selected package contributing to this campaign, total
            # campaign funding must meet the activation minimum.
            for index,(legs,*_) in enumerate(variables):
                if key in legs:
                    values=linear({key:1})
                    values[index]-=minor(conditional[key])
                    row(values,lo=0)
    for channel,cap in goals.channel_caps.items():
        row(linear({key:1 for key,item in candidates.items() if item[4]["platform"]==channel}),hi=minor(cap))
    for cap in portfolio.shared_caps:
        row(linear(dict.fromkeys(cap.campaigns,1)),hi=minor(cap.limit))
    exclusive=defaultdict(list)
    for index,(_,_,_,_,package) in enumerate(variables):
        if package and package.exclusive_group:
            exclusive[package.exclusive_group].append(index)
    for options in exclusive.values():
        row([int(i in options) for i in range(len(variables))],hi=1)
    if scenario.minimum_orders:
        row(linear({key:float(item[2]*quantum) for key,item in candidates.items()}),lo=scenario.minimum_orders)
    if portfolio.minimum_roas is not None:
        known={}
        for key,item in candidates.items():
            if item[3] is None:
                row(linear({key:1}),hi=0)
            else:
                known[key]=float(item[3]-portfolio.minimum_roas)
        row(linear(known),lo=0)
    if portfolio.maximum_cpa is not None:
        row(linear({key:float(portfolio.maximum_cpa*item[2]-1) for key,item in candidates.items()}),lo=0)
    objective=linear({key:-float(item[0]) for key,item in candidates.items()})
    result=milp(c=np.asarray(objective),integrality=[var[3] for var in variables],
                bounds=Bounds([var[1] for var in variables],[var[2] for var in variables]),
                constraints=LinearConstraint(matrix,lower,upper),
                options={"time_limit":4.0,"mip_rel_gap":0.0})
    if not result.success or result.x is None:
        if result.status==2:
            return {},[],"No joint plan satisfies the volume, package and portfolio constraints."
        return {},[],"The optimizer did not establish a verified optimum within the local time limit."
    allocation=defaultdict(lambda:D(0))
    selected=[]
    for (legs,_,_,_,package),value in zip(variables,result.x):
        units=round(float(value))
        if units:
            for key,quantity in legs.items():
                allocation[key]+=quantum*quantity*units
            if package:
                selected.append(package.key)
    return dict(allocation),sorted(selected),None
