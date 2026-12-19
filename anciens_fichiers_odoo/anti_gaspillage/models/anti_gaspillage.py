
from odoo import models, fields


class AntiGaspillage(models.Model):
    _name = 'anti.gaspillage'
    _description = 'Produit Anti-Gaspillage'

    name = fields.Char(string='Nom du produit', required=True)
    product_id = fields.Many2one(
        'product.product',
        string='Produit Odoo',
        required=True
    )
    quantity = fields.Float(string='Quantité disponible', required=True)
    expiration_date = fields.Date(string='Date de péremption')
    discount = fields.Float(string='Réduction (%)')
    price = fields.Float(string='Prix réduit')
    state = fields.Selection([
        ('available', 'Disponible'),
        ('sold', 'Vendu'),
        ('expired', 'Périmé'),
    ], string='État', default='available')
