const express = require('express');
const KecamatanController = require('../controllers/kecamatanController');

const router = express.Router();

router.get('/', KecamatanController.list);
router.post('/', KecamatanController.create);
router.put('/:id', KecamatanController.update);
router.delete('/:id', KecamatanController.remove);

module.exports = router;
