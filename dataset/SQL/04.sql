select o.id, c.name, sum(o.total) as spent
from orders o
inner join customers c on c.id = o.customer_id
group by o.id, c.name
having sum(o.total) > 100;
