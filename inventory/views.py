from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from .models import *
from .forms import *

def tenant(request):
    return getattr(request.user, "customer", None)

def scoped(qs, request):
    customer = tenant(request)
    return qs.filter(customer=customer) if customer else qs.none()

@login_required
def dashboard(request):
    customer = tenant(request)
    if not customer:
        messages.error(request, "Your user account is not linked to a hospital.")
        return redirect("/hospital/")
    items = Item.objects.filter(customer=customer, active=True)
    stock = {}
    for item in items:
        incoming = StockTransaction.objects.filter(customer=customer, item=item, transaction_type__in=["PURCHASE","ADJUST_IN"]).aggregate(v=Sum("quantity"))["v"] or Decimal("0")
        outgoing = StockTransaction.objects.filter(customer=customer, item=item, transaction_type__in=["ISSUE","RETURN","ADJUST_OUT"]).aggregate(v=Sum("quantity"))["v"] or Decimal("0")
        stock[item.pk] = incoming - outgoing
    low_stock = sum(1 for item in items if stock.get(item.pk, 0) <= item.reorder_level)
    context = {
        "items_count": items.count(),
        "categories_count": ItemCategory.objects.filter(customer=customer).count(),
        "suppliers_count": Supplier.objects.filter(customer=customer).count(),
        "departments_count": Department.objects.filter(customer=customer).count(),
        "low_stock_count": low_stock,
        "recent_transactions": StockTransaction.objects.filter(customer=customer).select_related("item")[:10],
    }
    return render(request, "inventory/dashboard.html", context)

@login_required
def category_list(request):
    rows = scoped(ItemCategory.objects.all(), request)
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            obj=form.save(commit=False); obj.customer=tenant(request); obj.save()
            messages.success(request,"Category saved."); return redirect("inventory:categories")
    else: form=CategoryForm()
    return render(request,"inventory/simple_list.html",{"title":"Item Categories","rows":rows,"form":form,"kind":"category"})

@login_required
def supplier_list(request):
    rows = scoped(Supplier.objects.all(), request)
    if request.method == "POST":
        form=SupplierForm(request.POST)
        if form.is_valid():
            obj=form.save(commit=False); obj.customer=tenant(request); obj.save()
            messages.success(request,"Supplier saved."); return redirect("inventory:suppliers")
    else: form=SupplierForm()
    return render(request,"inventory/simple_list.html",{"title":"Suppliers","rows":rows,"form":form,"kind":"supplier"})

@login_required
def department_list(request):
    rows = scoped(Department.objects.all(), request)
    if request.method == "POST":
        form=DepartmentForm(request.POST)
        if form.is_valid():
            obj=form.save(commit=False); obj.customer=tenant(request); obj.save()
            messages.success(request,"Department saved."); return redirect("inventory:departments")
    else: form=DepartmentForm()
    return render(request,"inventory/simple_list.html",{"title":"Departments","rows":rows,"form":form,"kind":"department"})


@login_required
def item_list(request):
    rows = scoped(
        Item.objects.select_related("category"),
        request
    )

    q = request.GET.get("q", "").strip()
    if q:
        rows = rows.filter(
            Q(name__icontains=q) |
            Q(item_code__icontains=q)
        )

    categories = scoped(ItemCategory.objects.all(), request)

    if request.method == "POST":
        form = ItemForm(request.POST)
        form.fields["category"].queryset = categories

        if form.is_valid():
            obj = form.save(commit=False)
            obj.customer = tenant(request)
            obj.save()

            messages.success(request, "Item saved.")
            return redirect("inventory:items")
    else:
        form = ItemForm()
        form.fields["category"].queryset = categories

    category_rates = {
        str(category.pk): {
            "purchase_rate": str(category.purchase_rate),
            "sale_rate": str(category.sale_rate),
        }
        for category in categories
    }

    return render(
        request,
        "inventory/items.html",
        {
            "rows": rows,
            "form": form,
            "q": q,
            "category_rates": category_rates,
        }
    )


@login_required
def purchase_create(request):
    customer = tenant(request)

    if not customer:
        return redirect("/hospital/")

    # Only this customer's suppliers and items
    suppliers = scoped(Supplier.objects.all(), request)
    items = scoped(Item.objects.all(), request)

    if request.method == "POST":
        form = PurchaseForm(request.POST)
        formset = PurchaseLineFormSet(request.POST)

    else:
        form = PurchaseForm()
        formset = PurchaseLineFormSet()

    # Set tenant-wise querysets BEFORE validation
    form.fields["supplier"].queryset = suppliers

    for line_form in formset.forms:
        line_form.fields["item"].queryset = items

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():

            with transaction.atomic():
                purchase = form.save(commit=False)
                purchase.customer = customer
                purchase.created_by = request.user
                purchase.save()

                formset.instance = purchase
                lines = formset.save()

                if not lines:
                    purchase.delete()
                    messages.error(
                        request,
                        "Add at least one purchase item."
                    )
                    return redirect("inventory:purchase")

                for line in lines:
                    if line.pk:
                        StockTransaction.objects.create(
                            customer=customer,
                            item=line.item,
                            transaction_type="PURCHASE",
                            quantity=line.quantity,
                            transaction_date=purchase.purchase_date,
                            reference=purchase.invoice_no,
                            batch_no=line.batch_no,
                            expiry_date=line.expiry_date,
                            created_by=request.user
                        )

            messages.success(
                request,
                "Purchase saved and stock updated."
            )
            return redirect("inventory:stock")

    # Item ID → Purchase Rate mapping
    item_purchase_rates = {
        str(item.pk): str(item.purchase_rate)
        for item in items
    }

    return render(
        request,
        "inventory/purchase_form.html",
        {
            "form": form,
            "formset": formset,
            "item_purchase_rates": item_purchase_rates,
        }
    )


@login_required
def issue_create(request):
    customer=tenant(request)
    if not customer: return redirect("/hospital/")
    if request.method=="POST":
        form=IssueForm(request.POST); fs=IssueLineFormSet(request.POST)
        form.fields["department"].queryset=scoped(Department.objects.all(),request)
        if form.is_valid() and fs.is_valid():
            with transaction.atomic():
                obj=form.save(commit=False); obj.customer=customer; obj.issued_by=request.user; obj.save()
                fs.instance=obj; lines=fs.save()
                if not lines:
                    obj.delete(); messages.error(request,"Add at least one item."); return redirect("inventory:issue")
                for line in lines:
                    if line.pk:
                        available=stock_balance(customer,line.item)
                        if line.quantity > available:
                            raise ValueError(f"Insufficient stock for {line.item.name}. Available: {available}")
                        StockTransaction.objects.create(customer=customer,item=line.item,transaction_type="ISSUE",quantity=line.quantity,transaction_date=obj.issue_date,reference=obj.issue_no,created_by=request.user)
            messages.success(request,"Department issue saved."); return redirect("inventory:stock")
    else:
        form=IssueForm(); fs=IssueLineFormSet()
        form.fields["department"].queryset=scoped(Department.objects.all(),request)
    for f in fs.forms: f.fields["item"].queryset=scoped(Item.objects.all(),request)
    return render(request,"inventory/issue_form.html",{"form":form,"formset":fs})

def stock_balance(customer,item):
    incoming=StockTransaction.objects.filter(customer=customer,item=item,transaction_type__in=["PURCHASE","ADJUST_IN"]).aggregate(v=Sum("quantity"))["v"] or Decimal("0")
    outgoing=StockTransaction.objects.filter(customer=customer,item=item,transaction_type__in=["ISSUE","RETURN","ADJUST_OUT"]).aggregate(v=Sum("quantity"))["v"] or Decimal("0")
    return incoming-outgoing

@login_required
def stock_list(request):
    customer=tenant(request)
    rows=[]
    if customer:
        for item in Item.objects.filter(customer=customer,active=True).select_related("category"):
            rows.append({"item":item,"balance":stock_balance(customer,item),"low":stock_balance(customer,item)<=item.reorder_level})
    return render(request,"inventory/stock.html",{"rows":rows})

@login_required
def low_stock_report(request):
    customer = tenant(request)

    if not customer:
        return redirect("/hospital/")

    items = Item.objects.filter(
        customer=customer,
        active=True
    ).select_related("category").order_by("name")

    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "all")

    if q:
        items = items.filter(
            Q(name__icontains=q) |
            Q(item_code__icontains=q) |
            Q(category__name__icontains=q)
        )

    rows = []

    for item in items:
        balance = stock_balance(customer, item)

        if balance <= 0:
            stock_status = "out"
        elif balance <= item.reorder_level:
            stock_status = "low"
        else:
            stock_status = "normal"

        if status == "low" and stock_status != "low":
            continue

        if status == "out" and stock_status != "out":
            continue

        if status == "normal" and stock_status != "normal":
            continue

        rows.append({
            "item": item,
            "balance": balance,
            "reorder_level": item.reorder_level,
            "status": stock_status,
        })

    context = {
        "rows": rows,
        "q": q,
        "status": status,
        "total_items": len(rows),
        "low_count": sum(1 for r in rows if r["status"] == "low"),
        "out_count": sum(1 for r in rows if r["status"] == "out"),
        "normal_count": sum(1 for r in rows if r["status"] == "normal"),
    }

    return render(
        request,
        "inventory/low_stock.html",
        context
    )

@login_required
def adjustment_create(request):
    customer=tenant(request)
    if request.method=="POST":
        form=AdjustmentForm(request.POST); form.fields["item"].queryset=scoped(Item.objects.all(),request)
        if form.is_valid():
            obj=form.save(commit=False); obj.customer=customer; obj.created_by=request.user
            if obj.transaction_type not in ["ADJUST_IN","ADJUST_OUT"]:
                form.add_error("transaction_type","Only adjustment in/out is allowed.")
            elif obj.transaction_type=="ADJUST_OUT" and obj.quantity>stock_balance(customer,obj.item):
                form.add_error("quantity","Adjustment exceeds available stock.")
            else:
                obj.save(); messages.success(request,"Stock adjustment saved."); return redirect("inventory:stock")
    else:
        form=AdjustmentForm(initial={"transaction_type":"ADJUST_IN"})
        form.fields["item"].queryset=scoped(Item.objects.all(),request)
    return render(request,"inventory/adjustment_form.html",{"form":form})

@login_required
def return_create(request):
    customer=tenant(request)
    if request.method=="POST":
        form=ReturnForm(request.POST)
        form.fields["supplier"].queryset=scoped(Supplier.objects.all(),request)
        form.fields["item"].queryset=scoped(Item.objects.all(),request)
        if form.is_valid():
            obj=form.save(commit=False); obj.customer=customer; obj.created_by=request.user
            if obj.quantity>stock_balance(customer,obj.item): form.add_error("quantity","Return exceeds available stock.")
            else:
                obj.save()
                StockTransaction.objects.create(customer=customer,item=obj.item,transaction_type="RETURN",quantity=obj.quantity,transaction_date=obj.return_date,reference=f"Return #{obj.pk}",batch_no=obj.batch_no,remarks=obj.reason,created_by=request.user)
                messages.success(request,"Purchase return recorded and stock reduced."); return redirect("inventory:stock")
    else:
        form=ReturnForm()
        form.fields["supplier"].queryset=scoped(Supplier.objects.all(),request)
        form.fields["item"].queryset=scoped(Item.objects.all(),request)
    return render(request,"inventory/return_form.html",{"form":form})

@login_required
def transactions(request):
    rows=scoped(StockTransaction.objects.select_related("item"),request)
    return render(request,"inventory/transactions.html",{"rows":rows[:300]})

@login_required
def expiry_report(request):
    today=timezone.localdate()
    rows=scoped(StockTransaction.objects.filter(expiry_date__isnull=False).select_related("item"),request).filter(expiry_date__lte=today).order_by("expiry_date")
    return render(request,"inventory/expiry.html",{"rows":rows,"today":today})
